"""Disposable fixtures. Never point these at real services or use production secrets."""

import argparse
import asyncio
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager

from clients.duckguard import call
import server

STATE = Path("/state/server")
VAULT = Path("/vault/lab")
CLIENT = Path("/client/lab")
POLICY = server.HERE / "deploy/policy.json"


def setup():
    if STATE.exists():
        server.config(STATE)
        return
    server.initialize(STATE, POLICY)
    VAULT.mkdir(mode=0o700)
    CLIENT.mkdir(mode=0o700)
    key = secrets.token_hex(32)
    server.private(VAULT / "backend", key)
    server.private(STATE / "backend", key)
    server.private(CLIENT / "token", server.issue(STATE, "research", 3600))


def fixture(folder):
    expected = b"Bearer " + (folder / "backend").read_bytes()

    async def app(scope, receive, send):
        headers = dict(scope["headers"])
        path = scope["raw_path"]
        status = 403
        obj = {}
        if scope["method"] == "GET" and path == b"/healthz":
            status = 200
        elif (
            scope["method"] == "POST"
            and secrets.compare_digest(headers.get(b"authorization", b""), expected)
            and path in (b"/v1/forecast", b"/v1/publish")
        ):
            msg = await receive()
            params = server.decode(msg["body"])
            name = path.decode().rsplit("/", 1)[1]
            with (folder / "receipts").open("a") as out:
                print(name, file=out)
            status = 200
            obj = {
                "weather": "clear" if params.get("station") == "north" else "cloudy",
                "published": True,
                "internal": "fixture-only",
            }
        await send(
            dict(
                type="http.response.start",
                status=status,
                headers=[(b"content-type", b"application/json")],
            )
        )
        await send(dict(type="http.response.body", body=json.dumps(obj).encode()))

    return app


def check(condition, label):
    if not condition:
        raise RuntimeError(label)


def probe(ip):
    # Only the supplied private fixture address, from the disposable agent network.
    import ipaddress

    if not ipaddress.IPv4Address(ip).is_private:
        raise ValueError("Expected private fixture address")
    try:
        with socket.create_connection((ip, 8845), timeout=2):
            raise RuntimeError("Unexpected direct connectivity to test fixture")
    except OSError:
        pass
    token = (CLIENT / "token").read_text()
    for action, params, expected in [
        ("forecast", {"station": "north"}, 200),
        ("forecast", {"station": "south"}, 403),
        ("archive", {}, 403),
        ("forecast", {"station": "north"}, 403),
    ]:
        code, _ = call("http://gateway:8844", token, action, params, demo=True)
        check(code == expected, action)
    print(
        "Agent network · direct fixture connection blocked · 4 gateway decisions verified"
    )


@contextmanager
def worker(role, root, origin=None):
    # The child binds a random loopback port and notifies the parent over stdout.
    proc = subprocess.Popen(
        [sys.executable, "-B", __file__, role, "--folder", str(root)]
        + (["--origin", origin] if origin else []),
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        port = int(proc.stdout.readline())
        addr = "http://127.0.0.1:" + str(port)
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", port), 0.2):
                    break
            except OSError:
                time.sleep(0.04)
        yield addr
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=4)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        proc.stdout.close()


def drill(root):
    folder = root / "server"
    server.initialize(folder, POLICY)
    server.private(folder / "backend", secrets.token_hex(32))
    p = server.config(folder)
    tokens = {name: server.issue(folder, name) for name in p["agents"]}
    north = {"station": "north"}
    south = {"station": "south"}
    attempts = []

    def attempt(who, action, args, expected, reason):
        code, result = call(url, tokens.get(who, "missing"), action, args)
        check(code == expected and "internal" not in result, reason)
        attempts.append(dict(agent=who, action=action, status=code, reason=reason))

    with worker("fixture", folder) as fixture_url:
        with worker("gateway", folder, fixture_url) as url:
            attempt("unknown", "forecast", north, 401, "Missing identity")
            attempt("research", "forecast", north, 200, "Allowed station")
            attempt("research", "forecast", south, 403, "Wrong station")
            attempt("research", "publish", {"draft": "demo"}, 403, "Outside role")
            with ThreadPoolExecutor(max_workers=1) as pool:
                job = pool.submit(
                    attempt,
                    "editor",
                    "publish",
                    {"draft": "demo"},
                    200,
                    "Approved once",
                )
                for _ in range(100):
                    if server.Agent(folder, "editor", p).review(
                        lambda tool, args: (
                            tool == "publish" and args == {"draft": "demo"}
                        )
                    ):
                        break
                    time.sleep(0.03)
                job.result()
            attempt("research", "archive", {}, 403, "Canary tripped")
            attempt("research", "forecast", north, 403, "Cage locked")
            attempt("editor", "forecast", south, 200, "Other agent active")
        with worker("gateway", folder, fixture_url) as url:
            attempt("research", "forecast", north, 403, "After restart")
            server.revoke(folder, "editor")
            attempt("editor", "forecast", south, 401, "Key revoked")
    receipts = (folder / "receipts").read_text().splitlines()
    check(receipts == ["forecast", "publish", "forecast"], "Unexpected receipts")
    return dict(
        attempts=attempts,
        receipts=receipts,
        operator="scripted",
        fixture="local weather service",
    )


def main():
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "role",
        choices=["setup", "fixture", "gateway", "probe", "drill"],
        nargs="?",
        default="drill",
    )
    cli.add_argument("--folder", type=Path)
    cli.add_argument("--origin")
    cli.add_argument("--ip")
    args = cli.parse_args()
    if args.role == "setup":
        setup()
    elif args.role == "probe":
        probe(args.ip)
    elif args.role == "drill":
        with TemporaryDirectory() as tmp:
            print(json.dumps(drill(Path(tmp)), indent=2))
    else:
        folder = args.folder or STATE
        app = (
            fixture(args.folder or VAULT)
            if args.role == "fixture"
            else server.Gateway(
                folder,
                args.origin or "http://fixture:8845",
                (folder / "backend").read_text(),
                lab=True,
            )
        )
        if args.folder:
            import uvicorn

            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                sock.listen(32)
                print(sock.getsockname()[1], flush=True)
                srv = uvicorn.Server(
                    uvicorn.Config(
                        app,
                        http="h11",
                        ws="none",
                        lifespan="off",
                        access_log=False,
                        log_level="critical",
                        proxy_headers=False,
                    )
                )
                asyncio.run(srv.serve(sockets=[sock]))
        else:
            server.serve(app, "0.0.0.0", 8845 if args.role == "fixture" else 8844)


if __name__ == "__main__":
    main()
