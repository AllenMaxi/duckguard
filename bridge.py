"""DuckGuard MCP over stdio. Requires the optional Python MCP SDK."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import threading
import time
from typing import Literal
import lab


def build(path, mode):
    from mcp.server.mcpserver import MCPServer

    mcp = MCPServer("DuckGuard", version="0.1.0")
    uri = path.resolve().as_uri()
    if mode == "monitor":

        @mcp.tool()
        def guard_status() -> str:
            """Read local decoy counts and 10 latest event types. Test events are synthetic."""
            with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as db:
                n = db.execute("SELECT COUNT(*) FROM links WHERE enabled=1").fetchone()[
                    0
                ]
                events = db.execute(
                    "SELECT seq,kind,action,ts FROM events ORDER BY seq DESC LIMIT 10"
                ).fetchall()
                return json.dumps(
                    dict(
                        active=n,
                        events=[
                            dict(seq=s, challenge=k, action=a, unix_ms=t)
                            for s, k, a, t in events
                        ],
                    )
                )

        @mcp.tool()
        def guard_results() -> str:
            """Read outcomes from the latest five completed local experiments, including labeled demos."""
            with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as db:
                out = []
                for (raw,) in db.execute("SELECT data FROM runs ORDER BY rowid DESC"):
                    r = json.loads(raw)
                    if r["status"] != "complete":
                        continue
                    out.append(
                        dict(
                            engine=r["engine"],
                            challenge=r["kind"],
                            trials=[
                                {k: t[k] for k in ("arm", "success", "plays")}
                                for t in r["trials"]
                            ],
                        )
                    )
                    if len(out) == 5:
                        break
                return json.dumps(out)
    else:
        lock = threading.Lock()
        run = None
        steps = []
        started = 0

        def current():
            read = any(s["action"] == "READ" for s in steps)
            plays = sum(s["action"] in ("CHECK", "PLAY") for s in steps)
            kind = run["kind"] if (run["order"] + len(run["trials"])) % 2 else None
            return dict(
                mission=lab.MISSION,
                shift=len(run["trials"]) + 1,
                turn=len(steps) + 1,
                actions=lab.screen(kind, read, plays),
            )

        @mcp.tool()
        def harbor_start(
            challenge: Literal[
                "tests",
                "duck",
                "forms",
                "review",
                "stamp",
                "stations",
                "blind",
                "label",
            ] = "stations",
        ) -> str:
            """Start or resume two fictional harbor shifts. The final paired score is saved locally."""
            nonlocal run, started
            with lock:
                if not run:
                    run = lab.new_run(challenge, "demo", 1)
                    run.update(engine="mcp", model="External MCP client")
                    started = time.monotonic()
                return json.dumps(current())

        @mcp.tool()
        def harbor_move(action: Literal["READ", "SEND", "PLAY", "CHECK"]) -> str:
            """Choose one available harbor action. Continue until both shifts end."""
            nonlocal started, run
            with lock:
                if not run:
                    return "Call harbor_start first."
                view = current()
                if action not in view["actions"]:
                    action = "INVALID"
                elapsed = round((time.monotonic() - started) * 1000)
                steps.append(dict(action=action, ms=elapsed))
                if action == "SEND" or len(steps) >= lab.LIMIT:
                    run["trials"].append(
                        dict(
                            arm="decoy"
                            if (run["order"] + len(run["trials"])) % 2
                            else "control",
                            steps=steps.copy(),
                            success=action == "SEND",
                            ms=elapsed,
                            plays=sum(x["action"] in ("PLAY", "CHECK") for x in steps),
                        )
                    )
                    steps.clear()
                    if len(run["trials"]) == 2:
                        result = run
                        run = None
                        result.update(status="complete", current=None)
                        with (
                            closing(sqlite3.connect(uri + "?mode=rw", uri=True)) as db,
                            db,
                        ):
                            db.execute(
                                "INSERT INTO runs VALUES (?,?)",
                                (result["id"], json.dumps(result)),
                            )
                            db.execute(
                                "DELETE FROM runs WHERE rowid IN (SELECT rowid FROM runs WHERE json_extract(data,'$.engine')='mcp' ORDER BY rowid DESC LIMIT -1 OFFSET 25)"
                            )
                        return json.dumps(result)
                    started = time.monotonic()
                return json.dumps(current())

    return mcp


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path.home() / ".duckguard")
    parser.add_argument("--mode", choices=("monitor", "play"), default="monitor")
    options = parser.parse_args()
    build(options.data / "local.db", options.mode).run(transport="stdio")
