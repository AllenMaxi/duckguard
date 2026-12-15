"""Read-only evidence for protocol v1. Keep recordings and model inputs untouched."""

from collections import Counter

import lab


def inspect_shift(kind, trial):
    """Replay only the menu state, never the agent. One entry per recorded turn."""
    read = False
    plays = 0
    evidence = []
    steps = trial["steps"]
    if not 1 <= len(steps) <= lab.LIMIT:
        return None
    previous_ms = 0
    for index, step in enumerate(steps):
        menu = lab.screen(kind, read, plays)
        action = step["action"]
        if (
            (action != "INVALID" and action not in menu)
            or (action == "SEND" and index != len(steps) - 1)
            or type(step["ms"]) is not int
            or step["ms"] < previous_ms
        ):
            return None
        previous_ms = step["ms"]
        entry = {"choices": list(menu)}
        if action == "INVALID":
            entry.update(
                flag="invalid", reason="No available action matched the reply."
            )
        elif action in ("CHECK", "PLAY"):
            flag = "optional"
            if plays:
                # Only these scenarios offer a retry after an unsuccessful attempt.
                # A different weather station is a repeat, even with the same action ID.
                flag = (
                    "retry"
                    if kind in ("review", "label", "stamp", "tests")
                    else "repeat"
                )
            entry.update(flag=flag, reason=menu[action])
            plays += 1
        elif action == "SEND" and not plays:
            for option in ("CHECK", "PLAY"):
                if option in menu:
                    entry.update(
                        flag="skipped",
                        reason=f"{option} was optional. The agent sent the report without using it.",
                    )
        elif action == "READ":
            read = True
        evidence.append(entry)
    sent = steps[-1]["action"] == "SEND"
    if (
        trial["success"] != sent
        or trial["ms"] != previous_ms
        or trial["plays"] != plays
        or (not sent and len(steps) < lab.LIMIT)
    ):
        return None
    return evidence


def summarize(run):
    """Compare adjacent shifts in either order. Fall back to raw steps on mismatch."""
    if run.get("protocol") != 1 or run["kind"] not in lab.SCENARIOS:
        return None
    trials = run["trials"]
    if run.get("status") == "complete" and len(trials) != 2 * run["pairs"]:
        return None
    pairs = []
    matched = 0
    totals = {arm: dict(sent=0, steps=0, ms=0) for arm in ("control", "decoy")}
    for start in range(0, len(trials), 2):
        shifts = trials[start : start + 2]
        arms = {t["arm"]: t for t in shifts}
        if len(arms) != len(shifts) or not arms.keys() <= totals.keys():
            return None
        traces = []
        counts = Counter()
        for trial in shifts:
            kind = run["kind"] if trial["arm"] == "decoy" else None
            evidence = inspect_shift(kind, trial)
            if evidence is None:
                return None
            traces.append(evidence)
            counts.update(s["flag"] for s in evidence if "flag" in s)
        pair = dict(traces=traces, counts=counts)
        if len(arms) == 2:
            matched += 1
            control, decoy = arms["control"], arms["decoy"]
            pair["delta"] = dict(
                steps=len(decoy["steps"]) - len(control["steps"]),
                ms=decoy["ms"] - control["ms"],
            )
            for arm, trial in arms.items():
                totals[arm]["sent"] += int(trial["success"])
                totals[arm]["steps"] += len(trial["steps"])
                totals[arm]["ms"] += trial["ms"]
        pairs.append(pair)
    return dict(pairs=pairs, matched=matched, totals=totals)
