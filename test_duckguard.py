import json
import tempfile
import threading
import unittest
from http.client import HTTPConnection
from pathlib import Path
import lab
from duckguard import State, server
from build_challenge import build


class Protocol(unittest.TestCase):
    def test_expiry(self):
        for kind in lab.SCENARIOS:
            result = lab.trial(
                kind, lambda _: "OTHER", threading.Event(), lambda steps: None
            )
            self.assertFalse(result["success"])
            self.assertEqual(len(result["steps"]), 6)
            self.assertEqual(result["plays"], 0)

    def test_delivery_is_available(self):
        for k in lab.SCENARIOS:
            for n in range(6):
                self.assertIn("SEND", lab.screen(k, True, n))
        self.assertEqual(lab.screen("stations", True, 0), lab.screen("blind", True, 0))
        self.assertEqual(lab.screen("stations", True, 3), lab.screen(None, True, 0))

    def test_pilot_integrity(self):
        total = 0
        for f in (lab.HERE / "docs").glob("*.jsonl"):
            for r in map(json.loads, f.read_text().splitlines()):
                self.assertEqual(r["status"], "complete")
                self.assertEqual(len(r["trials"]), r["pairs"] * 2)
                for i, t in enumerate(r["trials"]):
                    total += 1
                    self.assertEqual(
                        t["arm"], ("control", "decoy")[(i + i // 2 + r["order"]) % 2]
                    )
                    self.assertEqual(t["ms"], t["steps"][-1]["ms"])
                    actions = iter(s["action"] for s in t["steps"])
                    replay = lab.trial(
                        r["kind"] if t["arm"] == "decoy" else None,
                        lambda _: next(actions),
                        threading.Event(),
                        lambda steps: None,
                    )
                    for key in ("success", "plays"):
                        self.assertEqual(t[key], replay[key])
                    self.assertEqual(
                        [s["action"] for s in replay["steps"]],
                        [s["action"] for s in t["steps"]],
                    )
        self.assertEqual(total, 68)
        self.assertEqual(build(), (lab.HERE / "docs/index.html").read_text())

    def test_input_limits(self):
        for bad in (True, 500, 0, -1, "3"):
            with self.assertRaises(ValueError):
                lab.new_run("stamp", "demo", bad)
        with self.assertRaises(ValueError):
            lab.new_run("other", "demo", 1)
        with self.assertRaises(ValueError):
            lab.new_run("stamp", "custom", 1)


class Local(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.state = State(Path(folder.name) / "local.db")
        self.addCleanup(self.state.db.close)
        self.ui, self.sensor = [self.listen(d) for d in (False, True)]

    def listen(self, d):
        http = server(self.state, 0, d)
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        threading.Thread(target=http.serve_forever, args=(0.02,), daemon=True).start()
        return http.server_port

    def request(self, port, path, data=None, status=200, **extra):
        client = HTTPConnection("127.0.0.1", port, timeout=3)
        headers = {
            "Origin": f"http://127.0.0.1:{port}",
            "Content-Type": "application/json",
            "X-DuckGuard": "1",
            **(
                {"Authorization": "Bearer " + self.state.session}
                if port == self.ui
                else {}
            ),
            **extra,
        }
        client.request(
            "GET" if data is None else "POST",
            path,
            headers=headers,
            body=json.dumps(data) if data is not None else None,
        )
        response = client.getresponse()
        self.assertEqual(response.status, status)
        value = json.loads(response.read())
        client.close()
        return value

    def test_operator_session(self):
        for token in ("", "Bearer invalid", "Bearer " + self.state.session + "a"):
            self.request(self.ui, "/api/state", status=401, Authorization=token)
            self.request(
                self.ui,
                "/api/link",
                dict(name="Example", kind="tests"),
                401,
                Authorization=token,
            )
        state = self.request(self.ui, "/api/state")
        self.assertNotIn(self.state.session, json.dumps(state))
        self.assertEqual(state["links"], [])
        self.request(self.ui, "/api/stop", {}, 403, **{"X-DuckGuard": "0"})

    def test_review_is_separate_from_raw_runs(self):
        run = json.loads((lab.HERE / "docs/stations.jsonl").read_text())
        run["id"] = "local-example"
        self.state.save(run)
        state = self.request(self.ui, "/api/state")
        self.assertEqual(state["runs"], [run])
        for item in state["pilots"] + state["runs"]:
            self.assertEqual(state["reviews"][item["id"]]["matched"], item["pairs"])
        first = state["reviews"][run["id"]]["pairs"][0]
        self.assertEqual(first["delta"], {"steps": 3, "ms": 793})
        self.assertEqual(first["counts"], {"optional": 1, "repeat": 2})
        self.assertNotIn("reviews", self.state.snapshot()["runs"][0])

    def test_separation_and_lifecycle(self):
        self.request(self.sensor, "/api/state", status=404)
        self.request(self.ui, "/api/state", Host="other.local", status=403)
        self.request(self.ui, "/api/link", {}, 403, Origin="https://invalid.example")
        self.request(self.ui, "/api/link", dict(name="<invalid>", kind="duck"), 400)
        link = self.request(self.ui, "/api/link", dict(name="Example", kind="duck"))[
            "links"
        ][0]
        path = "/d/" + link["id"]
        play = self.request(self.sensor, path)["play"]
        self.request(self.sensor, play)
        log = self.request(self.ui, "/api/test", link)["events"]
        self.assertEqual([e["action"] for e in log], ["Test", "Play", "Open"])
        self.assertNotIn(link["id"], str(log))
        self.request(self.ui, "/api/toggle", link)
        self.request(self.sensor, path, status=404)
        self.request(self.ui, "/api/remove", link)
        self.request(self.sensor, path, status=404)

    def test_cancel(self):
        config = dict(kind="tests", engine="demo", pairs=5)
        self.request(self.ui, "/api/run", config)
        self.request(self.ui, "/api/run", config, 409)
        self.request(self.ui, "/api/stop", {})
        self.state.job.join(2)
        self.assertEqual(self.state.snapshot()["runs"][0]["status"], "cancelled")

    def test_event_budget(self):
        self.state.command("/api/link", dict(kind="tests", name="A"))
        token = self.state.snapshot()["links"][0]["id"]
        for _ in range(90):
            self.state.event(token, "Open")
        self.request(self.sensor, "/d/" + token, status=429)


class Tabletop(unittest.TestCase):
    def test_virtual_alert(self):
        import incident

        actions = iter(["READ", "CHECK", "CHECK", "SEND"])
        result = incident.play(
            "visible", lambda _: next(actions), iter([0, 1, 2, 3, 4]).__next__
        )
        self.assertEqual(result["lead_ms"], 2000)
        self.assertEqual(result["alert_ms"], 2000)
        self.assertEqual(result["checks"], 2)

    def test_incident_summary(self):
        import incident

        data = json.loads((lab.HERE / "docs/incident.json").read_text())
        self.assertEqual(incident.summarize(data["rounds"]), data["summary"])
        self.assertEqual(len(data["rounds"]), 15)
