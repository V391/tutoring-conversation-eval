"""Regression gate: a judge run may replace the baseline only if agreement with humans holds.

Fails (exit 1) when, against results/baseline.json:
- overall kappa drops by more than MAX_KAPPA_DROP, or
- kappa on 'telling' (the move that gives answers away) drops by more than MAX_TELLING_DROP, or
- any reply could not be parsed into a valid move.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAX_KAPPA_DROP = 0.05
MAX_TELLING_DROP = 0.10


def check(candidate, baseline):
    reasons = []
    drop = baseline["kappa"] - candidate["kappa"]
    if drop > MAX_KAPPA_DROP:
        reasons.append(f"overall kappa {candidate['kappa']:.3f} vs baseline {baseline['kappa']:.3f} "
                       f"(drop {drop:.3f} > {MAX_KAPPA_DROP})")
    t_drop = baseline["per_class"]["telling"]["kappa"] - candidate["per_class"]["telling"]["kappa"]
    if t_drop > MAX_TELLING_DROP:
        reasons.append(f"telling kappa {candidate['per_class']['telling']['kappa']:.3f} vs baseline "
                       f"{baseline['per_class']['telling']['kappa']:.3f} (drop {t_drop:.3f} > {MAX_TELLING_DROP})")
    if candidate.get("invalid", 0) > 0:
        reasons.append(f"{candidate['invalid']} replies had no valid move")
    return reasons


def main(argv):
    """python -m src.gate <run_name> : check results/runs/<run_name>.json against the baseline."""
    baseline = json.loads((ROOT / "results" / "baseline.json").read_text(encoding="utf-8"))
    failed = False
    for name in argv or [baseline["run"]]:
        cand = json.loads((ROOT / "results" / "runs" / f"{name}.json").read_text(encoding="utf-8"))
        reasons = check(cand["agreement"], baseline["agreement"])
        print(f"{name}: {'FAIL' if reasons else 'PASS'}")
        for r in reasons:
            print(f"  - {r}")
        failed |= bool(reasons)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
