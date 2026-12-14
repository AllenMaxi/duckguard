"""DuckGuard policy, admission and persistent circuit breaker. Standard library only."""

import hashlib
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

POLICY = "firewall.json"
STORE = "firewall.db"
NAME = re.compile(r"[a-zA-Z][a-zA-Z0-9_.-]{0,63}")
TTL = 45


def require(test):
    if not test:
        raise ValueError("Invalid policy or unsafe file permissions")


def unique(items):
    result = dict(items)
    require(len(items) == len(result))
    return result


def compact(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False, separators=(",", ":"))


def check_file(path):
    parent = path.parent.lstat()
    require(
        not path.parent.is_symlink()
        and parent.st_uid == os.getuid()
        and parent.st_mode & 0o077 == 0
    )
    stat = path.lstat()
    require(
        path.is_file()
        and not path.is_symlink()
        and stat.st_uid == os.getuid()
        and stat.st_mode & 0o077 == 0
    )


def policy(data):
    path = data / POLICY
    check_file(path)
    require(path.stat().st_size <= 65536)
    p = json.loads(path.read_bytes(), object_pairs_hook=unique)
    require(
        type(p) is dict
        and set(p) == {"command", "args", "tools", "max_per_minute", "deny_limit"}
    )
    require(type(p["command"]) is str and Path(p["command"]).is_absolute())
    require(
        type(p["args"]) is list
        and all(type(a) is str and "\x00" not in a for a in p["args"])
    )
    validate_rules(p)
    return p


def validate_rules(p):
    for field in ("max_per_minute", "deny_limit"):
        require(type(p[field]) is int and 1 <= p[field] <= 120)
    require(type(p["tools"]) is dict and 1 <= len(p["tools"]) <= 64)
    for name, r in p["tools"].items():
        require(
            NAME.fullmatch(name)
            and type(r) is dict
            and set(r) == {"mode", "description", "variants"}
        )
        require(r["mode"] in ("allow", "ask", "canary"))
        require(type(r["description"]) is str and 0 < len(r["description"]) <= 300)
        require(type(r["variants"]) is list and 1 <= len(r["variants"]) <= 100)
        for obj in r["variants"]:
            require(
                type(obj) is dict
                and len(obj) <= 16
                and obj.keys() == r["variants"][0].keys()
            )
            for key, v in obj.items():
                require(
                    NAME.fullmatch(key)
                    and type(v) in (str, int, bool)
                    and type(v) is type(r["variants"][0][key])
                )
                require(len(compact(v)) <= 256)
    return p


def init(data, config):
    data.mkdir(mode=0o700, parents=True, exist_ok=True)
    require(
        not data.is_symlink()
        and data.stat().st_uid == os.getuid()
        and not data.stat().st_mode & 0o077
    )
    if (data / STORE).exists():
        raise FileExistsError()
    with open(
        data / POLICY, "x", opener=lambda name, flags: os.open(name, flags, 0o600)
    ) as f:
        json.dump(config, f, indent=2)
    policy(data)
    init_storage(data)


def init_storage(data):
    fd = os.open(data / STORE, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
    os.close(fd)
    with closing(sqlite3.connect(data / STORE)) as db:
        db.executescript("""
        CREATE TABLE cage(id INTEGER PRIMARY KEY CHECK(id=1),reason TEXT NOT NULL,epoch INTEGER NOT NULL);
        INSERT INTO cage VALUES (1,'',0);
        CREATE TABLE requests(id TEXT PRIMARY KEY, policy TEXT, name TEXT, variant INTEGER, expires REAL, decision TEXT);
        CREATE TABLE audit(seq INTEGER PRIMARY KEY, ts INTEGER, name TEXT, event TEXT);
        CREATE TABLE budget(at REAL, denied INTEGER);
        """)


@contextmanager
def tx(data, write=True):
    path = data / STORE
    check_file(path)
    with (
        closing(
            sqlite3.connect(
                path.absolute().as_uri() + ("?mode=rw" if write else "?mode=ro"),
                uri=True,
                timeout=2,
            )
        ) as db,
        db,
    ):
        db.row_factory = sqlite3.Row
        if write:
            db.execute("BEGIN IMMEDIATE")
        yield db


def log(db, name, event):
    db.execute(
        "INSERT INTO audit(ts,name,event) VALUES(?,?,?)",
        (int(time.time() * 1000), name, event),
    )
    db.execute("DELETE FROM audit WHERE seq<=(SELECT max(seq)-500 FROM audit)")


def cage(db, reason):
    db.execute("UPDATE cage SET reason=?,epoch=epoch+1 WHERE id=1", (reason,))
    db.execute("DELETE FROM requests")
    log(db, "gate", reason or "released")


def operate(data, release=False):
    with tx(data) as db:
        if release:
            db.execute("DELETE FROM budget")
        cage(db, "" if release else "operator pause")


def snapshot(data):
    if not (data / STORE).exists():
        return None
    try:
        p = policy(data)
        with tx(data, False) as db:
            return dict(
                reason=db.execute("SELECT reason FROM cage WHERE id=1").fetchone()[0],
                pending=db.execute(
                    "SELECT count(*) FROM requests WHERE expires>? AND decision='pending'",
                    (time.time(),),
                ).fetchone()[0],
                tools={k: r["mode"] for k, r in p["tools"].items()},
                audit=[
                    dict(r)
                    for r in db.execute(
                        "SELECT * FROM audit ORDER BY seq DESC LIMIT 50"
                    )
                ],
            )
    except (
        ValueError,
        TypeError,
        AttributeError,
        IndexError,
        OSError,
        sqlite3.Error,
        RecursionError,
    ):
        return {"error": True}


class Gate:
    def __init__(self, data):
        self.data = data
        self.rules = policy(data)
        self.digest = hashlib.sha256(compact(self.rules).encode()).hexdigest()
        with tx(data, False) as db:
            self.epoch = db.execute("SELECT epoch FROM cage WHERE id=1").fetchone()[0]

    def current(self, db):
        state = db.execute("SELECT * FROM cage WHERE id=1").fetchone()
        return (
            not state["reason"]
            and self.epoch == state["epoch"]
            and compact(policy(self.data)) == compact(self.rules)
        )

    def admit(self, name, args):
        """Atomically evaluate a call and reserve a bounded dispatch slot."""
        p = self.rules
        rule = p["tools"].get(name)
        label = name if rule else "unlisted"
        with tx(self.data) as db:
            now = time.time()
            if not self.current(db):
                log(db, label, "inactive")
                return "blocked", None
            for stale in db.execute(
                "SELECT name FROM requests WHERE expires<=?", (now,)
            ).fetchall():
                log(db, stale["name"], "expired")
            db.execute("DELETE FROM requests WHERE expires<=?", (now,))
            db.execute("DELETE FROM budget WHERE at<=?", (now - 60,))
            if rule and rule["mode"] == "canary":
                log(db, label, "canary")
                cage(db, "canary tripped")
                return "blocked", None
            if (
                db.execute("SELECT count(*) FROM budget").fetchone()[0]
                >= p["max_per_minute"]
            ):
                cage(db, "rate exceeded")
                return "blocked", None
            match = None
            if rule and type(args) is dict:
                try:
                    value = compact(args)
                    match = next(
                        (
                            i
                            for i, v in enumerate(rule["variants"])
                            if compact(v) == value
                        ),
                        None,
                    )
                except (TypeError, ValueError, RecursionError):
                    pass
            db.execute("INSERT INTO budget VALUES(?,?)", (now, int(match is None)))
            if match is None:
                log(db, label, "denied")
                if (
                    db.execute("SELECT sum(denied) FROM budget").fetchone()[0]
                    >= p["deny_limit"]
                ):
                    cage(db, "deny limit")
                return "blocked", None
            if rule["mode"] == "ask":
                req = secrets.token_hex(16)
                db.execute(
                    "INSERT INTO requests VALUES(?,?,?,?,?,?)",
                    (req, self.digest, name, match, now + TTL, "pending"),
                )
                log(db, name, "pending")
                return "wait", req
            log(db, name, "admitted")
            return "forward", None

    def consume(self, req):
        with tx(self.data) as db:
            row = db.execute("SELECT * FROM requests WHERE id=?", (req,)).fetchone()
            if not row:
                return "blocked"
            result = row["decision"]
            if (
                row["expires"] <= time.time()
                or row["policy"] != self.digest
                or not self.current(db)
            ):
                result = "expired"
            if result == "pending":
                return "wait"
            db.execute("DELETE FROM requests WHERE id=?", (req,))
            log(db, row["name"], result)
            return "forward" if result == "approved" else "blocked"

    def review(self, confirm):
        with tx(self.data, False) as db:
            rows = db.execute(
                "SELECT * FROM requests WHERE decision='pending' AND expires>? AND policy=? ORDER BY expires, rowid",
                (time.time(), self.digest),
            ).fetchall()
        for row in rows:
            obj = self.rules["tools"][row["name"]]["variants"][row["variant"]]
            allowed = confirm(row["name"], obj)
            with tx(self.data) as db:
                if not self.current(db):
                    break
                db.execute(
                    "UPDATE requests SET decision=? WHERE id=? AND decision='pending' AND expires>?",
                    ("approved" if allowed else "rejected", row["id"], time.time()),
                )
        return len(rows)
