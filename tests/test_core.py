import json
import random
from pathlib import Path

import pytest

from src import data, gate, metrics, noise, outcome
from src.judge import parse_answer, render_item

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "mathdial_test.jsonl"


def test_kappa_perfect_and_chance():
    assert metrics.cohen_kappa(list("aabb"), list("aabb")) == 1.0
    # every label flipped on a balanced set: worse than chance
    assert metrics.cohen_kappa(list("aabb"), list("bbaa")) == -1.0


def test_kappa_known_value():
    # 2x2 table [[20,5],[10,15]]: po=0.7, pe=0.5 -> kappa 0.4
    a = ["y"] * 25 + ["n"] * 25
    b = ["y"] * 20 + ["n"] * 5 + ["y"] * 10 + ["n"] * 15
    assert metrics.cohen_kappa(a, b) == pytest.approx(0.4)


def test_summary_counts_invalid_replies():
    s = metrics.summarize(["focus", "telling"], ["focus", "banana"], data.MOVES)
    assert s["invalid"] == 1
    assert s["confusion"]["telling"]["invalid"] == 1


def test_split_turns_strips_labels():
    turns = data.split_turns("Teacher: (probing)Why 9?|EOM|Student: Because 12-3.|EOM|Teacher: (telling) Add 3.")
    assert [t["move"] for t in turns] == ["probing", None, "telling"]
    assert turns[0]["text"] == "Why 9?" and turns[2]["text"] == "Add 3."


def test_reference_set_is_stratified_and_label_free():
    items = data.build_reference_set(data.load_dialogues(RAW), per_move=25, seed=7)
    assert len(items) == 100
    assert {m: sum(it["human_move"] == m for it in items) for m in data.MOVES} == {m: 25 for m in data.MOVES}
    assert len({it["dialogue_index"] for it in items}) == 100  # one turn per dialogue (a problem can recur across dialogues)
    for it in items:  # the judge must never see a move label
        shown = render_item(it)
        assert not any(f"({m})" in shown for m in data.MOVES)
        assert not any(t["text"].startswith("(") and t["text"][1:8] in ("focus)", "probing", "telling", "generic") for t in it["context"])


def test_reference_set_is_reproducible():
    d = data.load_dialogues(RAW)
    assert data.build_reference_set(d, seed=7) == data.build_reference_set(d, seed=7)


def test_noise_is_deterministic_and_hides_digits():
    it = {"id": "t001", "context": [{"speaker": "student", "text": "I got 12 - 3 = 9."}], "target": "So 15 spoons?"}
    a, b = noise.noisy_item(it), noise.noisy_item(it)
    assert a == b
    assert not any(c.isdigit() for c in a["target"] + a["context"][0]["text"])
    assert "fifteen" in a["target"]


def test_number_words():
    assert noise.int_to_words(115) == "one hundred fifteen"
    assert noise.number_to_words("2.5") == "two point five"


def test_parse_answer_tolerates_wrapping():
    assert parse_answer('Here:\n```json\n[{"id": "t001", "move": "focus"}]\n```')[0]["move"] == "focus"


def _agreement(kappa, telling, invalid=0):
    return {"kappa": kappa, "invalid": invalid, "per_class": {"telling": {"kappa": telling}}}


def test_gate_passes_small_drop_and_fails_big_ones():
    base = _agreement(0.70, 0.80)
    assert gate.check(_agreement(0.67, 0.75), base) == []
    assert gate.check(_agreement(0.60, 0.80), base)          # overall drop 0.10
    assert gate.check(_agreement(0.70, 0.60), base)          # telling drop 0.20
    assert gate.check(_agreement(0.75, 0.85, invalid=1), base)  # unparseable reply


def test_telling_share_buckets():
    d = [{"self-correctness": "Yes", "conversation": "Teacher: (focus)a|EOM|Student: b|EOM|Teacher: (telling)c"},
         {"self-correctness": "No", "conversation": "Teacher: (probing)a|EOM|Student: b"}]
    t = {r["bucket"]: r for r in outcome.outcome_table(d)["table"]}
    assert t["no telling turns"]["n"] == 1 and t["no telling turns"]["not_solved_pct"] == 100.0
    assert t["26-50%"]["n"] == 1 and t["26-50%"]["solved_alone_pct"] == 100.0


def test_collapse_merges_focus_and_probing():
    assert metrics.collapse(['focus', 'probing', 'telling', 'generic', 'x']) == ['guide', 'guide', 'tell', 'generic', 'invalid']


def test_bootstrap_ci_brackets_point_estimate():
    h = ['a'] * 30 + ['b'] * 30
    j = ['a'] * 25 + ['b'] * 5 + ['a'] * 5 + ['b'] * 25
    lo, hi = metrics.bootstrap_kappa_ci(h, j, ['a', 'b'], n_boot=500)
    assert lo <= metrics.cohen_kappa(h, j) <= hi

