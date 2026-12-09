"""Does a conversation signal line up with an outcome? Uses the human move labels on every
test-split dialogue, and MathDial's 'self-correctness' field (did the student end up solving it,
judged by the tutor) as the outcome.

This is a correlation on observational data. Tutors tell more when a student is stuck, so
'more telling' and 'not solving alone' share a cause. The README says so and sketches the
experiment that would separate them.
"""
from collections import defaultdict

from .data import split_turns

OUTCOMES = {"Yes": "solved", "Yes, but I had to reveal the answer": "revealed", "No": "not_solved"}
BUCKETS = [("no telling turns", 0.0, 0.0), ("1-25% of tutor turns", 1e-9, 0.25),
           ("26-50%", 0.25 + 1e-9, 0.50), ("over 50%", 0.50 + 1e-9, 1.0)]


def telling_share(turns):
    tutor = [t for t in turns if t["speaker"] == "teacher" and t["move"]]
    if not tutor:
        return None
    return sum(t["move"] == "telling" for t in tutor) / len(tutor)


def outcome_table(dialogues):
    rows = defaultdict(lambda: {"n": 0, "solved": 0, "revealed": 0, "not_solved": 0})
    skipped = 0
    for d in dialogues:
        outcome = OUTCOMES.get(d.get("self-correctness"))
        share = telling_share(split_turns(d["conversation"]))
        if outcome is None or share is None:
            skipped += 1
            continue
        for name, lo, hi in BUCKETS:
            if lo <= share <= hi:
                rows[name]["n"] += 1
                rows[name][outcome] += 1
                break
    table = []
    for name, _, _ in BUCKETS:
        r = rows[name]
        n = r["n"]
        table.append({"bucket": name, "n": n,
                      "solved_alone_pct": round(100 * r["solved"] / n, 1) if n else None,
                      "answer_revealed_pct": round(100 * r["revealed"] / n, 1) if n else None,
                      "not_solved_pct": round(100 * r["not_solved"] / n, 1) if n else None})
    return {"table": table, "dialogues_used": sum(t["n"] for t in table), "skipped": skipped}
