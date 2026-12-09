# How it was built

Steps in the order they were done, enough to rebuild the repo from an empty folder.

## 1. Sources read

- The Nerdy Staff Data Scientist (Conversation Intelligence) posting, for the problem: LLM evaluation with
  reference datasets, rubrics, model-assisted and human review, inter-rater agreement and regression tests;
  speech-to-text input; connecting conversation behaviour to outcomes.
- The MathDial dataset card (https://huggingface.co/datasets/eth-nlped/mathdial): fields, the four teacher
  moves, the `self-correctness` outcome, CC BY 4.0 licence.

## 2. Data

```
mkdir -p data/raw
curl -L -o data/raw/mathdial_test.jsonl https://huggingface.co/datasets/eth-nlped/mathdial/resolve/main/test.jsonl
```

599 dialogues, 3,699 labelled tutor turns (focus 1,259, probing 952, generic 890, telling 598).
Only the test split is used.

`src/data.py` builds the reference set: dialogues shuffled with seed 7; from each, one random tutor turn whose
move still needs items; stop at 25 per move. Each item keeps the problem, the student's first wrong solution,
the conversation before the turn (labels stripped) and the turn itself. Written to `data/reference_set.jsonl`.

`src/noise.py` writes `data/reference_set_asr_noise.jsonl`: the same items with the spoken turns lowercased,
punctuation stripped, numbers and symbols written as words, fillers inserted (8% of words), some short
function words dropped (6%), and the speaker swapped on 15% of earlier turns. Seeded per item (seed 11).
The written problem and the student's written solution are left as they are.

## 3. Judge

- `prompts/judge_v1.txt`: the four moves defined for this task with boundary rules (a question that contains
  the answer is telling; naming the operation is telling; an opening "walk me through it" is generic). The
  examples use an invented problem so no test dialogue appears in the prompt.
- `prompts/judge_v2_short.txt`: the same moves at one line each, no boundary rules. Stands in for a prompt
  shortened to save tokens.
- `src/judge.py` sends 10 items per call to `claude -p` (Claude Code CLI 2.x) with `--tools ""`,
  `--strict-mcp-config`, `--setting-sources project`, `--system-prompt-file` and
  `CLAUDE_CODE_DISABLE_CLAUDE_MDS=1`, so no local settings or memory reach the judge. The system prompt is
  passed as a file because multi-line arguments are broken by the Windows `.cmd` shim (the first run failed
  on this). Each reply, its cost and its time are saved to `results/raw/<run>/batch_NN.json`.

## 4. Runs

`python run.py` ran four settings, 10 calls each, on 2026-12-10:

| Run | Prompt | Model | Items |
|---|---|---|---|
| `v1_haiku` | v1 | claude-haiku-5-5 | clean |
| `v2_short_prompt_haiku` | v2 | claude-haiku-5-5 | clean |
| `v1_sonnet` | v1 | claude-sonnet-5-5 | clean |
| `v1_haiku_asr_noise` | v1 | claude-haiku-5-5 | noisy |

All 400 replies parsed into a valid move. Total cost reported by the CLI: $0.43.

## 5. Checks

- `python -m pytest -q`: 13 tests pass (kappa against a hand-worked 2x2 table, label parsing, the reference set
  is 25 per move with one turn per dialogue and no labels shown to the judge, reproducibility, noise is
  deterministic and removes digits, the gate passes small drops and fails big ones, the outcome buckets).
- `python run.py --replay` re-scores from the saved replies without calling the model, and gives the same
  results.
- `python -m src.gate v1_haiku v2_short_prompt_haiku v1_sonnet v1_haiku_asr_noise`: PASS, FAIL, PASS, PASS.

## 6. Where each number in the README comes from

| README number | Source |
|---|---|
| kappa, intervals, accuracy, per-move kappa, telling kappa | `results/runs/<run>.json` `agreement`, from `src/metrics.py` |
| 3-way kappa (guide / tell / generic) | `agreement.collapsed_3way`; focus and probing merged into guide |
| "16 of 25 probing turns", "11 of 25 generic turns", "21 of 25 telling" | confusion tables in `results/scorecard.md` |
| example turn quoted in finding 2 | `results/runs/v1_haiku.json` `disagreements` |
| cost per 1,000 turns | `usage.cost_per_1000_turns_usd`: CLI-reported cost / 100 turns x 1,000 |
| outcome table | `results/summary.json` `outcome`, from `src/outcome.py` over all test dialogues (4 skipped: no outcome recorded) |
| gate PASS / FAIL | `src/gate.py` against `results/baseline.json` (the `v1_haiku` run): fail if kappa drops more than 0.05, telling kappa more than 0.10, or any reply is invalid |

Intervals are 2,000 bootstrap resamples of the 100 items, seed 0.
