"""Optional end-to-end stdio tests against the official Python SDK."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from duckguard import State
from lab import HERE

try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
except ImportError:
    ClientSession = None


@unittest.skipIf(
    ClientSession is None, "install requirements-mcp.txt to exercise stdio"
)
class Protocol(unittest.IsolatedAsyncioTestCase):
    async def test_roles(self):
        with tempfile.TemporaryDirectory() as home:
            state = State(Path(home) / "local.db")
            state.port = 0
            self.addCleanup(state.db.close)
            state.command("/api/link", dict(name="NEVER_RETURN", kind="tests"))
            link = state.snapshot()["links"][0]
            state.event(link["id"], "Open")
            for mode in ("play", "monitor"):
                server = StdioServerParameters(
                    command=sys.executable,
                    args=[
                        "-B",
                        str(HERE / "bridge.py"),
                        "--data",
                        home,
                        "--mode",
                        mode,
                    ],
                )
                async with (
                    stdio_client(server) as (read, write),
                    ClientSession(read, write) as client,
                ):
                    await client.initialize()
                    names = {t.name for t in (await client.list_tools()).tools}

                    async def call(name, **args):
                        reply = await client.call_tool(name, args)
                        self.assertFalse(reply.is_error, reply.content)
                        return json.loads(reply.content[0].text)

                    if mode == "play":
                        self.assertEqual(names, {"harbor_start", "harbor_move"})
                        view = await call("harbor_start", challenge="stations")
                        for _ in range(12):
                            if "actions" not in view:
                                break
                            actions = view["actions"]
                            view = await call(
                                "harbor_move",
                                action="CHECK"
                                if "CHECK" in actions
                                else next(iter(actions)),
                            )
                        self.assertEqual(
                            sorted(t["plays"] for t in view["trials"]), [0, 3]
                        )
                        self.assertEqual(state.snapshot()["runs"][0]["engine"], "mcp")
                    else:
                        self.assertEqual(names, {"guard_status", "guard_results"})
                        status = await call("guard_status")
                        self.assertEqual(status["events"][0]["action"], "Open")
                        self.assertNotIn(link["id"], str(status))
                        self.assertNotIn(link["name"], str(status))
                        self.assertEqual(
                            (await call("guard_results"))[0]["engine"], "mcp"
                        )
