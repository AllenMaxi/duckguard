"""DuckGuard private HTTP action gateway. Operator commands never use HTTP."""

import argparse
import asyncio
import hashlib
import http.client
import json
import os
import re
import secrets
import sqlite3
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import gate
from gate import compact, require, tx

HERE = Path(__file__).absolute().parent
IDENT = re.compile(r"[a-z][a-z0-9_-]{0,31}")
TOKEN = re.compile(r"([a-z][a-z0-9_-]{0,31})\.([a-f0-9]{64})")
LIMIT = 8192
ERRORS = (
    ValueError,
    KeyError,
    TypeError,
    RecursionError,
    AttributeError,
    OSError,
    sqlite3.Error,
    IndexError,
    http.client.HTTPException,
)


def private(path, data):
    with open(path, "x", opener=lambda n, flags: os.open(n, flags, 0o600)) as f:
        f.write(data)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def decode(raw):
    obj = json.loads(raw.decode("utf8"), object_pairs_hook=gate.unique)
    require(type(obj) is dict)
    compact(obj)
    return obj


def config(root):
    path = root / "policy.json"
    gate.check_file(path)
    require(path.stat().st_size <= 131072)
    p = decode(path.read_bytes())
    require(
        set(p) == {"agents", "routes", "origin"}
        and re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]{1,5})?", p["origin"])
        and type(p["routes"]) is dict
        and type(p["agents"]) is dict
    )
    require(1 <= len(p["agents"]) <= 64 and 1 <= len(p["routes"]) <= 64)
    for name, r in p["routes"].items():
        require(
            gate.NAME.fullmatch(name)
            and type(r) is dict
            and set(r) == {"path", "fields"}
        )
        require(
            re.fullmatch(r"(/[a-zA-Z0-9_-]+){1,8}", r["path"]) and len(r["path"]) <= 160
        )
        require(
            type(r["fields"]) is list
            and 1 <= len(r["fields"]) <= 16
            and all(gate.NAME.fullmatch(k) for k in r["fields"])
        )
    for name, r in p["agents"].items():
        require(
            IDENT.fullmatch(name)
            and type(r) is dict
            and set(r) == {"max_per_minute", "deny_limit", "tools"}
        )
        gate.validate_rules(r)
        for action, t in r["tools"].items():
            require((t["mode"] == "canary") == (action not in p["routes"]))
    return p


def initialize(root, policy):
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    require(policy.stat().st_size <= 131072)
    private(root / "policy.json", policy.read_text())
    for name in config(root)["agents"]:
        folder = root / name
        folder.mkdir(mode=0o700)
        gate.init_storage(folder)
        with tx(folder) as db:
            db.execute(
                "CREATE TABLE credential(id INTEGER PRIMARY KEY CHECK(id=1), hash TEXT, expires INTEGER)"
            )
            db.execute("INSERT INTO credential VALUES(1,'',0)")


def credential(db):
    return db.execute("SELECT hash,expires FROM credential WHERE id=1").fetchone()


def issue(root, name, ttl=900):
    p = config(root)
    require(name in p["agents"] and 1 <= ttl <= 86400)
    token = name + "." + secrets.token_hex(32)
    with tx(root / name) as db:
        db.execute(
            "UPDATE credential SET hash=?,expires=? WHERE id=1",
            (digest(token + digest(compact(p))), int(time.time()) + ttl),
        )
        db.execute("UPDATE cage SET epoch=epoch+1")
        db.execute("DELETE FROM requests")
        gate.log(db, "identity", "rotated")
    return token


def revoke(root, name):
    require(name in config(root)["agents"])
    with tx(root / name) as db:
        db.execute("UPDATE credential SET hash='',expires=0")
        gate.cage(db, "revoked")


class Agent(gate.Gate):
    def __init__(self, root, name, p, token=None):
        require(name in p["agents"])
        self.data = root / name
        self.rules = p["agents"][name]
        self.digest = digest(compact(p))
        self.token_hash = digest(token + self.digest) if token is not None else None
        with tx(self.data, False) as db:
            self.epoch = db.execute("SELECT epoch FROM cage WHERE id=1").fetchone()[0]
            if not self.valid(db):
                raise PermissionError()

    def valid(self, db):
        if self.token_hash is None:
            return True  # trusted terminal review only
        key, expiry = credential(db)
        return secrets.compare_digest(key, self.token_hash) and time.time() < expiry

    def current(self, db):
        reason, epoch = db.execute(
            "SELECT reason,epoch FROM cage WHERE id=1"
        ).fetchone()
        return (
            not reason
            and self.epoch == epoch
            and self.valid(db)
            and digest(compact(config(self.data.parent))) == self.digest
        )


def snapshot(root):
    if not root.exists():
        return None
    try:
        p = config(root)
        agents = []
        events = []
        for name, r in p["agents"].items():
            with tx(root / name, False) as db:
                locked = db.execute("SELECT reason FROM cage WHERE id=1").fetchone()[0]
                expiry = credential(db)[1]
                pending = db.execute(
                    "SELECT count(*) FROM requests WHERE expires>? AND decision='pending'",
                    (time.time(),),
                ).fetchone()[0]
                agents.append(
                    dict(
                        name=name,
                        locked=locked,
                        expiry=expiry,
                        pending=pending,
                        tools={k: v["mode"] for k, v in r["tools"].items()},
                        limit=r["max_per_minute"],
                    )
                )
                events.extend(
                    dict(row, agent=name)
                    for row in db.execute(
                        "SELECT * FROM audit ORDER BY seq DESC LIMIT 50"
                    )
                )
        return dict(
            agents=agents,
            events=sorted(events, key=lambda e: e["ts"], reverse=True)[:50],
        )
    except ERRORS:
        return {"error": True}


def forward(origin, key, route, body):
    conn = (
        http.client.HTTPSConnection
        if origin.scheme == "https"
        else http.client.HTTPConnection
    )(origin.hostname, origin.port, timeout=4)
    try:
        conn.request(
            "POST",
            route["path"],
            compact(body).encode(),
            {
                "Authorization": "Bearer " + key,
                "Content-Type": "application/json",
                "Connection": "close",
            },
        )
        res = conn.getresponse()
        require(
            res.status == 200
            and res.getheader("Content-Type", "").split(";")[0] == "application/json"
            and res.getheader("Content-Encoding") is None
        )
        raw = res.read(65537)
        require(len(raw) <= 65536)
        obj = decode(raw)
        out = {k: obj[k] for k in route["fields"]}
        require(
            all(type(v) in (str, bool, int) for v in out.values())
            and len(compact(out)) <= LIMIT
        )
        return out
    finally:
        conn.close()


class Gateway:
    def __init__(self, root, origin, key, lab=False, preview=False):
        self.p = config(root)
        self.root = root
        require(
            origin == self.p["origin"]
            or (
                lab
                and origin.startswith("http://")
                and self.p["origin"] == "https://weather.invalid"
            )
        )
        self.origin = urlsplit(origin)
        require(
            self.origin.hostname
            and self.origin.netloc
            and not self.origin.username
            and not self.origin.password
            and not self.origin.path
            and not self.origin.query
            and not self.origin.fragment
            and re.fullmatch(r"[a-zA-Z0-9.-]+(:[0-9]{1,5})?", self.origin.netloc)
        )
        require(
            self.origin.scheme == "https"
            or (
                lab
                and re.fullmatch(r"http://(127\.0\.0\.1|fixture):[0-9]{1,5}", origin)
            )
        )
        require(
            1 <= (self.origin.port or 443) <= 65535
            and re.fullmatch(r"[A-Za-z0-9._~-]{32,512}", key)
        )
        self.key = key
        self.preview = preview
        for name in self.p["agents"]:
            Agent(root, name, self.p)

    async def dispatch(self, token, action, body):
        match = TOKEN.fullmatch(token)
        if not match or match[1] not in self.p["agents"]:
            return 401, {}
        try:
            a = Agent(self.root, match[1], self.p, token)
        except PermissionError:
            return 401, {}
        decision, req = a.admit(action, body)
        try:
            if decision == "wait":
                async with asyncio.timeout(gate.TTL):
                    while decision == "wait":
                        await asyncio.sleep(0.2)
                        decision = a.consume(req)
            if decision != "forward":
                return 403, {}
            # Recheck inside the worker, after any executor queue delay.
            deadline = time.monotonic() + 6
            try:
                return await asyncio.wait_for(
                    asyncio.to_thread(self.deliver, a, action, body, deadline), 6
                )
            except ERRORS:
                with tx(a.data) as db:
                    gate.log(db, action, "unconfirmed")
                return 502, {}
        finally:
            if req:
                with tx(a.data) as db:
                    db.execute("DELETE FROM requests WHERE id=?", (req,))

    def deliver(self, a, action, body, deadline):
        with tx(a.data) as db:
            if not a.current(db) or time.monotonic() >= deadline:
                gate.log(db, action, "cancelled")
                return 403, {}
            gate.log(db, action, "preview" if self.preview else "dispatch")
        if self.preview:
            return 200, {"preview": True}
        result = forward(self.origin, self.key, self.p["routes"][action], body)
        with tx(a.data) as db:
            gate.log(db, action, "returned")
        return 200, result

    async def request(self, scope, receive):
        path = scope["raw_path"]
        if scope["query_string"]:
            return 400, {}
        if scope["method"] == "GET" and path == b"/healthz":
            if config(self.root) != self.p:
                return 503, {}
            for n in self.p["agents"]:
                Agent(self.root, n, self.p)
            return 200, {"ready": True}
        m = re.fullmatch(rb"/v1/actions/([a-zA-Z][a-zA-Z0-9_.-]{0,63})", path)
        if not m or scope["method"] != "POST":
            return 404, {}
        headers = scope["headers"]

        def values(name):
            return [v for k, v in headers if k == name]

        auth = values(b"authorization")
        if len(auth) != 1 or not auth[0].startswith(b"Bearer "):
            return 401, {}
        size = values(b"content-length")
        if (
            len(size) != 1
            or not re.fullmatch(rb"[0-9]{1,4}", size[0])
            or not 1 <= int(size[0]) <= LIMIT
            or values(b"content-type") != [b"application/json"]
            or any(
                values(h)
                for h in (b"transfer-encoding", b"content-encoding", b"origin")
            )
        ):
            return 400, {}
        raw = bytearray()
        async with asyncio.timeout(3):
            while True:
                msg = await receive()
                if msg["type"] != "http.request":
                    return 400, {}
                raw.extend(msg["body"])
                if len(raw) > int(size[0]):
                    return 400, {}
                if not msg.get("more_body"):
                    break
        if len(raw) != int(size[0]):
            return 400, {}
        try:
            body = decode(raw)
            token = auth[0][7:].decode("ascii")
        except (ValueError, RecursionError):
            return 400, {}
        return await self.dispatch(token, m[1].decode(), body)

    async def __call__(self, scope, receive, send):
        try:
            status, out = await self.request(scope, receive)
        except ERRORS:
            status, out = 503, {}
        if status != 200:
            out = {"error": "blocked" if status < 500 else "unavailable"}
            print(
                compact(
                    {
                        "status": status,
                        "event": "request_failed",
                        "ts": int(time.time() * 1000),
                    }
                ),
                file=sys.stderr,
                flush=True,
            )
        await send(
            dict(
                type="http.response.start",
                status=status,
                headers=[
                    (b"content-type", b"application/json"),
                    (b"cache-control", b"no-store"),
                    (b"connection", b"close"),
                    (b"x-content-type-options", b"nosniff"),
                ],
            )
        )
        await send(dict(type="http.response.body", body=compact(out).encode()))


def serve(app, host, port, cert=None, key=None):
    import uvicorn

    uvicorn.run(
        app,
        host=host,
        port=port,
        http="h11",
        ws="none",
        lifespan="off",
        access_log=False,
        proxy_headers=False,
        server_header=False,
        limit_concurrency=32,
        timeout_keep_alive=2,
        timeout_graceful_shutdown=6,
        h11_max_incomplete_event_size=16384,
        ssl_certfile=cert,
        ssl_keyfile=key,
        log_level="critical",
    )


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "op",
        choices="init issue revoke review pause release status export serve".split(),
    )
    cli.add_argument("agent", nargs="?")
    cli.add_argument("--root", type=Path, default=Path.home() / ".duckguard/server")
    cli.add_argument("--policy", type=Path, default=HERE / "deploy/policy.json")
    cli.add_argument("--ttl", type=int, default=900)
    cli.add_argument("--origin")
    cli.add_argument("--key-file", type=Path)
    cli.add_argument("--port", type=int, default=8844)
    cli.add_argument("--listen", default="127.0.0.1")
    cli.add_argument("--cert")
    cli.add_argument("--cert-key")
    cli.add_argument("--preview", action="store_true")
    args = cli.parse_args()
    root = args.root
    name = args.agent
    if args.op == "init":
        initialize(root, args.policy)
        return
    p = config(root)
    if args.op in ("status", "export"):
        report = snapshot(root)
        require(report and not report.get("error"))
        if args.op == "status":
            print(json.dumps(report, indent=2))
        else:
            for n in p["agents"]:
                with tx(root / n, False) as db:
                    for row in db.execute("SELECT * FROM audit ORDER BY seq"):
                        print(compact(dict(row, agent=n)))
        return
    if args.op == "serve":
        require(
            args.origin and args.key_file and bool(args.cert) == bool(args.cert_key)
        )
        require(args.listen == "127.0.0.1" or args.cert)
        gate.check_file(args.key_file)
        app = Gateway(
            root, args.origin, args.key_file.read_text().strip(), preview=args.preview
        )
        serve(app, args.listen, args.port, args.cert, args.cert_key)
        return
    require(name in p["agents"])
    if args.op == "issue":
        print(issue(root, name, args.ttl))
    if args.op == "revoke":
        revoke(root, name)
    if args.op == "pause":
        gate.operate(root / name)
    if args.op in ("release", "review"):
        require(sys.stdin.isatty())
        if args.op == "release":
            if input(f"Release {name}? Type RELEASE > ") == "RELEASE":
                gate.operate(root / name, True)
        else:
            Agent(root, name, p).review(
                lambda tool, obj: (
                    input(
                        f"{p['origin']}{p['routes'][tool]['path']} · {name} · {tool} · {compact(obj)} · type ALLOW once > "
                    )
                    == "ALLOW"
                )
            )


if __name__ == "__main__":
    try:
        main()
    except ERRORS:
        sys.exit(
            "DuckGuard stopped. Check arguments, state, policy and private file permissions."
        )
