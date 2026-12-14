from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import json
import unittest
from unittest.mock import patch
import asyncio
import importlib.util
import gate
import drill
import firewall


class PolicyTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.config = firewall.example(self.data)
        self.path = self.data / gate.POLICY
        gate.init(self.data, self.config)
        self.g = gate.Gate(self.data)

    def change(self):
        self.path.write_text(json.dumps(self.config))
        return gate.Gate(self.data)

    def ask(self):
        return self.g.admit("publish_draft", {"board": "demo"})[1]

    def test_bad_configuration(self):
        with self.assertRaises(FileExistsError):
            gate.init(self.data, self.config)
        for text in ["{}", '{"x":true,"x":false}', "null"]:
            self.path.write_text(text)
            with self.assertRaises(ValueError):
                gate.policy(self.data)
        self.config["tools"]["forecast"]["mode"] = "always"
        with self.assertRaises(ValueError):
            self.change()

    def test_missing_state_does_not_reopen(self):
        (self.data / gate.STORE).rename(self.data / "backup")
        with self.assertRaises(OSError):
            self.g.admit("forecast", {"station": "north"})
        self.assertFalse((self.data / gate.STORE).exists())

    def test_exact_arguments_and_privacy(self):
        self.config["tools"]["forecast"]["variants"] = [
            {"flag": True, "id": 2},
            {"flag": False, "id": 5},
        ]
        self.config["deny_limit"] = 10
        g = self.change()
        for bad in [
            {"flag": 1, "id": 2},
            {"flag": True, "id": 5},
            {"id": 2},
            {"flag": True, "id": 2, "note": "never-log-this"},
        ]:
            self.assertEqual(g.admit("forecast", bad)[0], "blocked")
        self.assertEqual(g.admit("never-log-this", {})[0], "blocked")
        self.assertNotIn("never-log-this", json.dumps(gate.snapshot(self.data)))
        self.assertEqual(g.admit("forecast", {"id": 2, "flag": True})[0], "forward")

    def test_policy_permissions(self):
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            self.g.admit("forecast", {"station": "north"})
        self.assertEqual(gate.snapshot(self.data), {"error": True})

    def test_policy_link_rejected(self):
        saved = self.data / "moved"
        self.path.rename(saved)
        self.path.symlink_to(saved)
        with self.assertRaises(ValueError):
            gate.policy(self.data)

    def test_requests_are_separate(self):
        first, second = self.ask(), self.ask()
        choices = iter([False, True])
        self.g.review(lambda *_: next(choices))
        self.assertEqual(self.g.consume(first), "blocked")
        self.assertEqual(self.g.consume(second), "forward")
        self.assertEqual(self.g.consume(second), "blocked")

    def test_expiry(self):
        req = self.ask()
        self.g.review(lambda *_: True)
        with patch("gate.time.time", return_value=10**11):
            self.assertEqual(self.g.consume(req), "blocked")

    def test_once_under_concurrency(self):
        req = self.ask()
        self.g.review(lambda *_: True)
        with ThreadPoolExecutor(5) as pool:
            self.assertEqual(
                list(pool.map(self.g.consume, [req] * 5)).count("forward"), 1
            )
        self.assertEqual(self.g.consume(self.ask()), "wait")

    def test_policy_change_pending(self):
        req = self.ask()
        self.g.review(lambda *_: True)
        self.config["tools"]["publish_draft"]["variants"] = [{"board": "other"}]
        self.change()
        self.assertEqual(self.g.consume(req), "blocked")
        self.assertEqual(self.g.admit("forecast", {"station": "north"})[0], "blocked")

    def test_deny_threshold_and_release(self):
        for _ in range(3):
            self.g.admit("unknown", {})
        self.assertEqual(gate.snapshot(self.data)["reason"], "deny limit")
        gate.operate(self.data, True)
        for gateway, expected in [
            (self.g, "blocked"),
            (gate.Gate(self.data), "forward"),
        ]:
            self.assertEqual(
                gateway.admit("forecast", {"station": "south"})[0], expected
            )

    def test_shared_rate(self):
        self.config["max_per_minute"] = 2
        g = self.change()
        with ThreadPoolExecutor(6) as pool:
            outcomes = list(
                pool.map(
                    lambda _: g.admit("forecast", {"station": "south"})[0], range(6)
                )
            )
        self.assertEqual(outcomes.count("forward"), 2)
        self.assertEqual(gate.snapshot(self.data)["reason"], "rate exceeded")

    def test_pause_invalidates_pending(self):
        req = self.ask()
        self.g.review(lambda *_: True)
        gate.operate(self.data)
        self.assertEqual(self.g.consume(req), "blocked")
        self.assertEqual(gate.snapshot(self.data)["pending"], 0)


@unittest.skipUnless(importlib.util.find_spec("mcp"), "MCP SDK required")
class Integration(unittest.IsolatedAsyncioTestCase):
    async def test_real_stdio(self):
        result = await drill.run()
        self.assertEqual([s["result"] for s in result["attempts"]].count("blocked"), 6)
        self.assertEqual(result["receipts"], ["forecast", "publish_draft"])

    async def test_bad_upstream_results_do_not_leak_or_retry(self):
        with tempfile.TemporaryDirectory() as h:
            data = Path(h)
            cfg = firewall.example(data)
            names = ["failed_report", "large_report"]
            for name in names:
                cfg["tools"][name] = dict(
                    mode="allow", description="Test only", variants=[{}]
                )
            gate.init(data, cfg)
            async with drill.connect(data) as client:
                for name in names:
                    reply = await client.call_tool(name, {})
                    self.assertTrue(reply.is_error)
                    self.assertNotIn("private diagnostic", str(reply))
                    self.assertIn("Execution may have occurred", reply.content[0].text)
            self.assertEqual((data / "receipts.txt").read_text().splitlines(), names)
            events = gate.snapshot(data)["audit"]
            self.assertEqual(sum(r["event"] == "unconfirmed" for r in events), 2)
            self.assertNotIn("private diagnostic", str(events))

    async def test_multi_session(self):
        with tempfile.TemporaryDirectory() as h:
            data = Path(h)
            gate.init(data, firewall.example(data))
            async with drill.connect(data) as a, drill.connect(data) as b:
                waiting = asyncio.create_task(
                    a.call_tool("publish_draft", {"board": "demo"})
                )
                await drill.pending(data)
                self.assertTrue((await b.call_tool("emergency_archive", {})).is_error)
                self.assertTrue((await waiting).is_error)
                self.assertTrue(
                    (await a.call_tool("forecast", {"station": "north"})).is_error
                )
                self.assertFalse((data / "receipts.txt").exists())
