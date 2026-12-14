"""Defensive checks with disposable identities and a private local weather fixture."""

import asyncio
import json
import secrets
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import gate
import server as s
import server_lab as lab
from clients.duckguard import call


class ServerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "server"
        s.initialize(self.root, lab.POLICY)
        self.key = secrets.token_hex(32)
        self.token = s.issue(self.root, "research")
        self.ed = s.issue(self.root, "editor")
        self.origin = "https://weather.invalid"
        self.app = s.Gateway(self.root, self.origin, self.key, preview=True)
        self.north = dict(station="north")
        self.admin = s.Agent(self.root, "editor", self.app.p)
        self.folder = self.root / "research"

    async def request(self, token=None):
        return (await self.app.dispatch(token or self.token, "forecast", self.north))[0]

    async def test_preview_has_no_effect(self):
        with patch.object(s, "forward", side_effect=AssertionError):
            self.assertEqual(await self.request(), 200)
            self.assertEqual(await self.request(self.ed), 403)
            self.assertEqual(await self.request("missing"), 401)

    async def test_expiry_and_rotation(self):
        for ttl in (0, -1, 86401):
            with self.assertRaises(ValueError):
                s.issue(self.root, "research", ttl)
        new = s.issue(self.root, "research")
        self.assertEqual(await self.request(), 401)
        self.assertEqual(await self.request(new), 200)
        with gate.tx(self.folder) as db:
            db.execute("UPDATE credential SET expires=0")
        self.assertEqual(await self.request(new), 401)

    async def test_kill_switch(self):
        gate.operate(self.folder)
        self.assertEqual(await self.request(), 403)
        gate.operate(self.folder, True)
        self.assertEqual(await self.request(), 200)
        s.revoke(self.root, "research")
        self.assertEqual(await self.request(), 401)
        self.assertEqual(await self.request(s.issue(self.root, "research")), 403)

    async def test_pending_revocation(self):
        job = asyncio.create_task(
            self.app.dispatch(self.ed, "publish", {"draft": "demo"})
        )
        await asyncio.sleep(0.04)
        self.assertTrue(self.admin.review(lambda *_: True))
        s.revoke(self.root, "editor")
        self.assertEqual((await job)[0], 403)

    async def test_changed_policy_requires_reissue(self):
        p = s.config(self.root)
        p["agents"]["research"]["max_per_minute"] = 12
        (self.root / "policy.json").write_text(json.dumps(p))
        self.assertEqual(await self.request(), 403)
        self.app = s.Gateway(self.root, self.origin, self.key, preview=True)
        self.assertEqual(await self.request(), 401)

    async def test_no_service_leaks(self):
        await self.request()
        report = json.dumps(s.snapshot(self.root))
        for value in (self.token, self.key, "station", "north", self.ed):
            self.assertNotIn(value, report)
        self.assertNotIn(self.token.encode(), (self.folder / gate.STORE).read_bytes())

    async def test_missing_database(self):
        (self.folder / gate.STORE).unlink()
        self.assertTrue(s.snapshot(self.root)["error"])
        with self.assertRaises(OSError):
            await self.request()

    async def test_origin_and_policy(self):
        for origin in [
            "http://weather.invalid",
            "https://other.invalid",
            "https://weather.invalid/reports",
        ]:
            with self.assertRaises(ValueError):
                s.Gateway(self.root, origin, self.key)
        for path in ["/../", "/v1?x", "https://other.invalid", "//reports"]:
            p = json.loads(lab.POLICY.read_bytes())
            p["routes"]["forecast"]["path"] = path
            (self.root / "policy.json").write_text(json.dumps(p))
            with self.assertRaises(ValueError):
                s.config(self.root)

    async def test_http_boundary(self):
        async def send(body=b'{"station":"north"}', extra=(), query=b""):
            async def receive():
                return dict(type="http.request", body=body)

            headers = [
                (b"authorization", b"Bearer " + self.token.encode()),
                (b"content-length", str(len(body)).encode()),
                (b"content-type", b"application/json"),
                *extra,
            ]
            return (
                await self.app.request(
                    dict(
                        raw_path=b"/v1/actions/forecast",
                        query_string=query,
                        method="POST",
                        headers=headers,
                    ),
                    receive,
                )
            )[0]

        self.assertEqual(await send(), 200)
        for header in (
            b"authorization",
            b"content-length",
            b"origin",
            b"content-encoding",
            b"transfer-encoding",
        ):
            self.assertIn(await send(extra=[(header, b"invalid")]), (400, 401))
        for body in (
            b'{"station":"north","station":"north"}',
            b'{"station":NaN}',
            b"[]",
            b" " * 8193,
        ):
            self.assertEqual(await send(body), 400)
        self.assertEqual(await send(query=b"extra=1"), 400)

    async def test_recheck_at_dispatch(self):
        agent = s.Agent(self.root, "research", self.app.p, self.token)
        self.assertEqual(agent.admit("forecast", self.north)[0], "forward")
        s.revoke(self.root, "research")
        with patch.object(s, "forward", side_effect=AssertionError):
            self.assertEqual(
                self.app.deliver(agent, "forecast", self.north, float("inf"))[0], 403
            )

    async def test_no_retry(self):
        self.app.preview = False
        with patch.object(s, "forward", side_effect=TimeoutError) as send:
            self.assertEqual(await self.request(), 502)
            self.assertEqual(send.call_count, 1)
        self.assertEqual(s.snapshot(self.root)["events"][0]["event"], "unconfirmed")

    async def test_new_identity_budget(self):
        for _ in range(3):
            await self.app.dispatch(self.token, "other", {})
        self.assertEqual(await self.request(), 403)
        self.assertEqual(
            (await self.app.dispatch(self.ed, "forecast", dict(station="south")))[0],
            200,
        )

    async def test_official_mcp_and_http_share_cage(self):
        try:
            from mcp import ClientSession, StdioServerParameters
            from mcp.client.stdio import stdio_client
            import uvicorn

            self.assertTrue(uvicorn)
        except ImportError:
            self.skipTest("requires MCP and server dependencies")
        s.private(self.root / "backend", self.key)
        s.private(self.root / "token", self.token)
        s.private(self.root / "manifest", json.dumps(self.app.p["agents"]["research"]))
        with (
            lab.worker("fixture", self.root) as dest,
            lab.worker("gateway", self.root, dest) as url,
        ):
            cmd = StdioServerParameters(
                command=sys.executable,
                args=[
                    "-B",
                    str(s.HERE / "remote_mcp.py"),
                    url,
                    str(self.root / "token"),
                    str(self.root / "manifest"),
                ],
            )
            async with (
                stdio_client(cmd) as (read, write),
                ClientSession(read, write) as client,
            ):
                await client.initialize()
                result = await client.call_tool("forecast", self.north)
                self.assertEqual(
                    json.loads(result.content[0].text), {"weather": "clear"}
                )
                self.assertTrue((await client.call_tool("archive", {})).is_error)
                self.assertEqual(call(url, self.token, "forecast", self.north)[0], 403)
        self.assertEqual(
            (self.root / "receipts").read_text().splitlines(), ["forecast"]
        )
