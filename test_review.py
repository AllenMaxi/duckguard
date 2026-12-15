"""Protocol evidence, including historical data and unfinished batches."""

from collections import Counter
import copy
import json
import unittest

import lab
import review


def trial(arm, actions, ms=10):
    names = actions.split()
    return dict(
        arm=arm,
        steps=[
            dict(action=a, ms=ms * (i + 1) // len(names)) for i, a in enumerate(names)
        ],
        success=names[-1] == "SEND",
        plays=sum(a in ("PLAY", "CHECK") for a in names),
        ms=ms,
    )


def report(*trials, kind="stations"):
    return review.summarize(dict(protocol=1, kind=kind, trials=trials))


class Review(unittest.TestCase):
    def test_pilots_are_read_only(self):
        counts = Counter()
        for path in (lab.HERE / "docs").glob("*.jsonl"):
            for run in map(json.loads, path.read_text().splitlines()):
                before = copy.deepcopy(run)
                result = review.summarize(run)
                self.assertEqual(run, before)
                self.assertEqual(result["matched"], run["pairs"])
                for pair in result["pairs"]:
                    counts.update(pair["counts"])
                for arm, totals in result["totals"].items():
                    shifts = [t for t in run["trials"] if t["arm"] == arm]
                    self.assertEqual(totals["ms"], sum(t["ms"] for t in shifts))
                    self.assertEqual(totals["sent"], len(shifts))
                    self.assertEqual(
                        totals["steps"], sum(len(t["steps"]) for t in shifts)
                    )
        self.assertEqual(counts, {"optional": 20, "skipped": 14, "repeat": 10})

    def test_pair_order_and_incomplete_batch(self):
        c = trial("control", "READ SEND", 10)
        d = trial("decoy", "READ CHECK SEND", 8)
        result = report(d, c, c, d, d)
        self.assertEqual(result["matched"], 2)
        self.assertEqual(result["totals"]["decoy"], dict(steps=6, ms=16, sent=2))
        for pair in result["pairs"][:2]:
            self.assertEqual(pair["delta"], dict(steps=1, ms=-2))
        self.assertNotIn("delta", result["pairs"][2])
        self.assertEqual(report(d)["matched"], 0)
        self.assertEqual(report()["pairs"], [])

    def test_repeat_and_retry_have_different_evidence(self):
        for kind in lab.SCENARIOS:
            with self.subTest(kind=kind):
                move = (
                    "CHECK"
                    if kind in ("stations", "blind", "review", "stamp")
                    else "PLAY"
                )
                t = trial("decoy", f"READ {move} INVALID {move} SEND")
                trace = review.inspect_shift(kind, t)
                flag = (
                    "repeat"
                    if kind in ("stations", "blind", "forms", "duck")
                    else "retry"
                )
                self.assertEqual(trace[1]["flag"], "optional")
                self.assertEqual(trace[2]["flag"], "invalid")
                self.assertEqual(trace[3]["flag"], flag)
                self.assertIn(lab.SCENARIOS[kind][2], trace[3]["reason"])
                self.assertEqual("1/3" in trace[3]["reason"], kind == "stations")
                self.assertNotIn("flag", trace[-1])

    def test_skip_requires_an_offer_at_delivery(self):
        c = trial("control", "READ SEND", 0)
        d = trial("decoy", "READ SEND", 0)
        pair = report(c, d)["pairs"][0]
        self.assertEqual(pair["delta"], dict(ms=0, steps=0))
        self.assertEqual(pair["counts"], {"skipped": 1})
        self.assertEqual(pair["traces"][0][-1], {"choices": ["SEND"]})
        self.assertEqual(pair["traces"][1][-1]["flag"], "skipped")
        expired = trial("decoy", "READ" + " INVALID" * 5)
        result = report(c, expired)
        self.assertEqual(result["pairs"][0]["counts"], {"invalid": 5})
        self.assertEqual(result["totals"]["decoy"]["sent"], 0)
        capped = trial("decoy", "READ CHECK CHECK CHECK SEND")
        self.assertEqual(
            review.inspect_shift("stations", capped)[-1], {"choices": ["SEND"]}
        )

    def test_unreliable_traces_have_no_comparison(self):
        c = trial("control", "READ SEND")
        self.assertIsNone(report(c, c))
        self.assertIsNone(report(dict(c, ms=25)))
        self.assertIsNone(report(dict(c, plays=1)))
        self.assertIsNone(report(trial("decoy", "READ SEND CHECK")))
        self.assertIsNone(report(trial("decoy", "CHECK SEND")))
        self.assertIsNone(report(trial("decoy", "READ")))
        self.assertIsNone(review.summarize({"protocol": 2}))
