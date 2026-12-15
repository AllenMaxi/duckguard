"""Loopback-only decoy monitor and experiment controller."""

import argparse
from collections import deque
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import re
import secrets
import signal
import shlex
import sys
import sqlite3
import threading
import time

import lab
import review
import gate
import server as control


class State:
    def __init__(self, path):
        self.data = str(Path(path).absolute().parent)
        self.session = secrets.token_urlsafe(32)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS links(id TEXT PRIMARY KEY,kind TEXT,name TEXT,enabled INTEGER,ts INTEGER);
        CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY AUTOINCREMENT,id TEXT,kind TEXT,name TEXT,action TEXT,ts INTEGER);
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,data TEXT);
        """)
        self.job = None
        self.stop = threading.Event()
        self.timestamps = deque()
        for row in self.db.execute("SELECT data FROM runs").fetchall():
            run = json.loads(row[0])
            if run["status"] in ("starting", "running"):
                run.update(status="interrupted", current=None)
                self.save(run)

    def save(self, run):
        with self.lock:
            self.db.execute(
                "INSERT INTO runs VALUES (?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data",
                (run["id"], json.dumps(run)),
            )
            self.db.execute(
                "DELETE FROM runs WHERE rowid NOT IN (SELECT rowid FROM runs ORDER BY rowid DESC LIMIT 100)"
            )

    def all(self, query):
        return list(map(dict, self.db.execute(query)))

    def snapshot(self):
        with self.lock:
            python = str(
                Path(sys.executable)
                if sys.prefix != sys.base_prefix
                else (lab.PYTHON if lab.PYTHON.is_file() else sys.executable)
            )
            pilots = [
                json.loads(line)
                for file in sorted((lab.HERE / "docs").glob("*.jsonl"))
                for line in file.read_text().splitlines()
            ]
            runs = [
                json.loads(r[0])
                for r in self.db.execute("SELECT data FROM runs ORDER BY rowid DESC")
            ]
            return dict(
                dataArg=""
                if Path(self.data) == Path.home() / ".duckguard"
                else " --data " + shlex.quote(self.data),
                guard=gate.snapshot(Path(self.data)),
                service=control.snapshot(Path(self.data) / "server"),
                serviceDrill=json.loads(
                    (lab.HERE / "docs/server-drill.json").read_text()
                ),
                drill=json.loads((lab.HERE / "docs/firewall-drill.json").read_text()),
                gateway=[
                    python,
                    "-B",
                    str(lab.HERE / "firewall.py"),
                    "serve",
                    "--data",
                    self.data,
                ],
                bridge=[
                    python,
                    "-B",
                    str(lab.HERE / "bridge.py"),
                    "--data",
                    self.data,
                ],
                incident=json.loads((lab.HERE / "docs/incident.json").read_text()),
                pilots=pilots,
                runs=runs,
                reviews={r["id"]: review.summarize(r) for r in pilots + runs},
                links=self.all("SELECT * FROM links ORDER BY rowid DESC"),
                events=self.all(
                    "SELECT seq,name,kind,action,ts FROM events ORDER BY seq DESC LIMIT 200"
                ),
                model=lab.MODEL.stem if lab.ready() else None,
                scenarios=lab.SCENARIOS,
                mission=lab.MISSION,
                port=self.port,
            )

    def event(self, token, action):
        with self.lock:
            link = self.db.execute(
                "SELECT * FROM links WHERE id=? AND enabled=1", (token,)
            ).fetchone()
            if not link:
                return None
            now = time.monotonic()
            while self.timestamps and self.timestamps[0] < now - 60:
                self.timestamps.popleft()
            if len(self.timestamps) >= 90:
                raise OverflowError()
            self.timestamps.append(now)
            self.db.execute(
                "INSERT INTO events(id,kind,name,action,ts) VALUES(?,?,?,?,?)",
                (token, link["kind"], link["name"], action, round(time.time() * 1000)),
            )
            self.db.execute(
                "DELETE FROM events WHERE seq<=(SELECT max(seq)-200 FROM events)"
            )
            return link["kind"]

    def command(self, path, data):
        with self.lock:
            if path == "/api/link":
                name = data["name"].strip()
                if (
                    not re.fullmatch(r"[\w .-]{1,36}", name)
                    or data["kind"] not in lab.SCENARIOS
                ):
                    raise ValueError()
                if self.db.execute("SELECT count(*) FROM links").fetchone()[0] >= 32:
                    raise ValueError()
                self.db.execute(
                    "INSERT INTO links VALUES(?,?,?,1,?)",
                    (
                        secrets.token_urlsafe(24),
                        data["kind"],
                        name,
                        round(time.time() * 1000),
                    ),
                )
            elif path in ("/api/toggle", "/api/remove", "/api/test"):
                token = data["id"]
                if not isinstance(token, str):
                    raise ValueError()
                if path == "/api/test":
                    if not self.event(token, "Test"):
                        raise ValueError()
                else:
                    sql = (
                        "DELETE FROM links WHERE id=?"
                        if path == "/api/remove"
                        else "UPDATE links SET enabled=1-enabled WHERE id=?"
                    )
                    if not self.db.execute(sql, (token,)).rowcount:
                        raise ValueError()
            elif path == "/api/run":
                if self.job and self.job.is_alive():
                    raise RuntimeError()
                run = lab.new_run(data["kind"], data["engine"], data["pairs"])
                self.stop.clear()
                self.save(run)
                self.job = threading.Thread(
                    target=lab.execute, args=(run, self.stop, self.save)
                )
                self.job.start()
            elif path == "/api/stop":
                self.stop.set()
            else:
                raise ValueError()


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)

    def log_message(self, *args):
        pass  # URLs contain private link IDs

    def send(self, status, data, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'",
        )
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        state = self.server.state
        host = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get_all("Host") != [host]:
            return self.send(403, {})
        if self.server.decoy:
            match = re.fullmatch(r"/d/([\w-]{32})(/play)?", self.path)
            if match and self.command == "GET":
                try:
                    kind = state.event(match[1], "Play" if match[2] else "Open")
                except OverflowError:
                    return self.send(429, {})
                if kind:
                    title, start, again = lab.SCENARIOS[kind]
                    return self.send(
                        200,
                        dict(
                            challenge=title,
                            message=again if match[2] else start,
                            play=f"/d/{match[1]}/play",
                        ),
                    )
            return self.send(404, {})
        if self.path.startswith("/api/") or self.command == "POST":
            supplied = self.headers.get_all("Authorization", [])
            expected = ("Bearer " + state.session).encode("ascii")
            if len(supplied) != 1 or not secrets.compare_digest(
                supplied[0].encode("latin1"), expected
            ):
                return self.send(
                    401, {"error": "Open the private startup link in your terminal."}
                )
        if self.command == "POST":
            if (
                self.headers.get_all("Origin") != ["http://" + host]
                or self.headers.get_all("Content-Type") != ["application/json"]
                or "Transfer-Encoding" in self.headers
                or len(self.headers.get_all("Content-Length", [])) != 1
                or self.headers.get("X-DuckGuard") != "1"
            ):
                return self.send(403, {})
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 1024:
                    raise ValueError()
                state.command(self.path, json.loads(self.rfile.read(size)))
            except (KeyError, ValueError, TypeError, AttributeError, RecursionError):
                return self.send(400, {"error": "Check your settings or link limit."})
            except RuntimeError:
                return self.send(409, {"error": "An experiment is already running."})
            except OverflowError:
                return self.send(
                    429, {"error": "Event limit reached. Try in one minute."}
                )
            return self.send(200, state.snapshot())
        if self.path == "/api/state":
            return self.send(200, state.snapshot())
        if self.path == "/challenge.html":
            return self.send(
                200,
                (lab.HERE / "docs/index.html").read_bytes(),
                "application/octet-stream",
            )
        files = {
            "/": ("index.html", "text/html"),
            "/app.js": ("app.js", "text/javascript"),
            "/art.js": ("art.js", "text/javascript"),
            "/review.css": ("review.css", "text/css"),
            "/style.css": ("style.css", "text/css"),
            "/duck.svg": ("duck.svg", "image/svg+xml"),
        }
        if self.path not in files:
            return self.send(404, {})
        name, mime = files[self.path]
        self.send(200, (lab.HERE / "static" / name).read_bytes(), mime)

    do_POST = do_GET


class LocalServer(ThreadingHTTPServer):
    """Keep independent concurrency budgets for the sensor and operator UI."""

    def __init__(self, *args):
        self.slots = threading.BoundedSemaphore(16)
        super().__init__(*args)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def server(state, port, decoy=False):
    http = LocalServer(("127.0.0.1", port), Handler)
    http.state = state
    http.decoy = decoy
    if decoy:
        state.port = http.server_port
    return http


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", default=8787, type=int)
    parser.add_argument("--sensor", default=8788, type=int)
    parser.add_argument("--data", type=Path, default=Path.home() / ".duckguard")
    args = parser.parse_args()
    os.umask(0o077)
    args.data.mkdir(parents=True, exist_ok=True)
    if (
        args.data.is_symlink()
        or args.data.stat().st_uid != os.getuid()
        or args.data.stat().st_mode & 0o077
    ):
        raise SystemExit("Use a private, owner-only data directory.")
    for name in ("local.db", "lock"):
        path = args.data / name
        if path.is_symlink() or path.exists():
            gate.check_file(path)
    import fcntl

    lock = (args.data / "lock").open("a")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("Data directory in use.")
    state = State(args.data / "local.db")

    def finish(*_):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, finish)
    with server(state, args.port) as ui, server(state, args.sensor, True) as sensor:
        threading.Thread(target=sensor.serve_forever, daemon=True).start()
        print(
            f"DuckGuard • Private link, keep secret • http://127.0.0.1:{ui.server_port}/#session={state.session}",
            flush=True,
        )
        try:
            ui.serve_forever()
        except KeyboardInterrupt:
            state.stop.set()
            sensor.shutdown()
            if state.job:
                state.job.join()


if __name__ == "__main__":
    main()
