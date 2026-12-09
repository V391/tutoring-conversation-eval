"""One command: data -> judge runs -> agreement -> regression gate -> outcome link -> results.

  python run.py            calls Claude through the Claude Code CLI for any batch not saved yet
  python run.py --replay   re-scores the saved replies only (what CI does; no model calls)
"""
import json
import sys
from pathlib import Path

from src import data, gate, metrics, noise, outcome
from src.judge import run_judge

ROOT = Path(__file__).resolve().parent
RAW = ROOT / "data" / "raw" / "mathdial_test.jsonl"
REF = ROOT / "data" / "reference_set.jsonl"
NOISY = ROOT / "data" / "reference_set_asr_noise.jsonl"

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
RUNS = [
    # name, items file, prompt, model, what it tests
    ("v1_haiku", "clean", "prompts/judge_v1.txt", HAIKU, "baseline: full rubric, Haiku"),
    ("v2_short_prompt_haiku", "clean", "prompts/judge_v2_short.txt", HAIKU, "prompt change: rubric cut to one line per move"),
    ("v1_sonnet", "clean", "prompts/judge_v1.txt", SONNET, "model change: same prompt, Sonnet"),
    ("v1_haiku_asr_noise", "noisy", "prompts/judge_v1.txt", HAIKU, "input change: same turns as speech-to-text output"),
]
BASELINE = "v1_haiku"


def main(replay=False):
    dialogues = data.load_dialogues(RAW)
    items = data.build_reference_set(dialogues, per_move=25, seed=7)
    data.write_jsonl(items, REF)
    noisy = [noise.noisy_item(it, seed=11) for it in items]
    data.write_jsonl(noisy, NOISY)
    sets = {"clean": items, "noisy": noisy}
    human = {it["id"]: it["human_move"] for it in items}

    (ROOT / "results" / "runs").mkdir(parents=True, exist_ok=True)
    summaries = {}
    for name, which, prompt, model, what in RUNS:
        labels, usage = run_judge(sets[which], name, prompt, model, replay=replay)
        ids = [it["id"] for it in items]
        judge_moves = [str(labels.get(i, {}).get("move", "")).lower() for i in ids]
        agreement = metrics.summarize([human[i] for i in ids], judge_moves, data.MOVES)
        disagreements = [
            {"id": i, "human": human[i], "judge": jm, "evidence": labels.get(i, {}).get("evidence"),
             "target": next(it["target"] for it in sets[which] if it["id"] == i)}
            for i, jm in zip(ids, judge_moves) if jm != human[i]]
        usage["cost_per_1000_turns_usd"] = round(1000 * usage["cost_usd"] / len(ids), 3)
        run = {"run": name, "what": what, "items": which, "usage": usage,
               "agreement": agreement, "disagreements": disagreements}
        (ROOT / "results" / "runs" / f"{name}.json").write_text(
            json.dumps(run, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        summaries[name] = run

    base_path = ROOT / "results" / "baseline.json"
    if not base_path.exists():
        base_path.write_text(json.dumps({"run": BASELINE, "agreement": summaries[BASELINE]["agreement"]},
                                        indent=1), encoding="utf-8", newline="\n")
    baseline = json.loads(base_path.read_text(encoding="utf-8", newline="\n"))
    gate_results = {n: gate.check(s["agreement"], baseline["agreement"]) for n, s in summaries.items()}

    out = outcome.outcome_table(dialogues)
    write_summary(summaries, gate_results, out, len(items))
    print(json.dumps({n: {"kappa": s["agreement"]["kappa"], "ci": s["agreement"]["kappa_ci95"],
                          "k3": s["agreement"]["collapsed_3way"], "acc": s["agreement"]["accuracy"],
                          "telling_kappa": s["agreement"]["per_class"]["telling"]["kappa"],
                          "gate": "FAIL" if gate_results[n] else "PASS",
                          "cost_per_1000": s["usage"]["cost_per_1000_turns_usd"]}
                      for n, s in summaries.items()}, indent=1))
    print(json.dumps(out, indent=1))


def write_summary(summaries, gate_results, out, n_items):
    (ROOT / "results" / "summary.json").write_text(json.dumps(
        {"runs": {n: {"what": s["what"], "agreement": {k: v for k, v in s["agreement"].items() if k != "confusion"},
                      "usage": s["usage"], "gate": gate_results[n]} for n, s in summaries.items()},
         "outcome": out}, indent=1), encoding="utf-8", newline="\n")
    L = ["# Scorecard", "", f"Reference set: {n_items} tutor turns from the MathDial test split, "
         "25 per move, at most one turn per dialogue (seed 7). Written by `python run.py`. "
         "Intervals are 95% bootstrap intervals over the 100 items.", "",
         "| Run | What changed | Accuracy | Kappa, 4 moves | Kappa, guide/tell/generic | Telling kappa | Gate | Cost per 1,000 turns |",
         "|---|---|---|---|---|---|---|---|"]
    for n, s in summaries.items():
        a = s["agreement"]
        c = a["collapsed_3way"]
        L.append(f"| `{n}` | {s['what']} | {a['accuracy']:.2f} | {a['kappa']:.2f} "
                 f"({a['kappa_ci95'][0]:.2f} to {a['kappa_ci95'][1]:.2f}) | {c['kappa']:.2f} "
                 f"({c['kappa_ci95'][0]:.2f} to {c['kappa_ci95'][1]:.2f}) | "
                 f"{a['per_class']['telling']['kappa']:.2f} | {'FAIL' if gate_results[n] else 'PASS'} | "
                 f"${s['usage']['cost_per_1000_turns_usd']:.2f} |")
    for n, s in summaries.items():
        a = s["agreement"]
        L += ["", f"## `{n}`", "", "Per move (one-vs-rest):", "",
              "| Move | Kappa | Precision | Recall | Human n | Judge n |", "|---|---|---|---|---|---|"]
        for m, p in a["per_class"].items():
            L.append(f"| {m} | {p['kappa']:.2f} | {p['precision']} | {p['recall']} | {p['human_n']} | {p['judge_n']} |")
        L += ["", "Confusion (rows human, columns judge):", "",
              "| human \\ judge | " + " | ".join(data.MOVES + ["invalid"]) + " |",
              "|---" * (len(data.MOVES) + 2) + "|"]
        for h, row in a["confusion"].items():
            L.append(f"| {h} | " + " | ".join(str(row[j]) for j in data.MOVES + ["invalid"]) + " |")
        if gate_results[n]:
            L += ["", "Gate failed: " + "; ".join(gate_results[n])]
    L += ["", "## Telling share vs outcome (all test dialogues, human labels)", "",
          "| Share of tutor turns that are telling | Dialogues | Solved alone | Answer revealed | Not solved |",
          "|---|---|---|---|---|"]
    for r in out["table"]:
        L.append(f"| {r['bucket']} | {r['n']} | {r['solved_alone_pct']}% | {r['answer_revealed_pct']}% | {r['not_solved_pct']}% |")
    (ROOT / "results" / "scorecard.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main(replay="--replay" in sys.argv)
