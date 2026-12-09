# Tutoring Conversation Eval

## What this is

Nerdy's Conversation Intelligence team turns call, chat and session transcripts into signals, and needs
evaluation methods that show an LLM labeller "is accurate, consistent, and safe to rely on" and that "catch
regressions when models or prompts change". This repo is a small version of that for one signal: what a
tutor is doing in each turn (guiding the student to a step, probing their reasoning, telling them part of the
answer, or small talk). It scores a Claude judge against labels the tutors gave their own turns, gates prompt
and model changes on agreement with those labels, stress-tests the judge on speech-to-text style input, and
checks whether the signal lines up with whether the student solved the problem.

The data is [MathDial](https://huggingface.co/datasets/eth-nlped/mathdial) (CC BY 4.0): 599 public
tutoring dialogues where real teachers tutored a simulated student through a math word problem and labelled
each of their own turns. Nothing here uses Nerdy's data or systems.

```mermaid
flowchart TD
    subgraph BUILT["How it is built"]
        D["599 public tutoring dialogues<br/>each tutor turn labelled by the tutor who wrote it"]
        D --> R["Reference set: 100 tutor turns<br/>25 per move, one per dialogue"]
        R --> J1["Claude judge, full rubric<br/>Haiku: the baseline"]
        R --> J2["Prompt change:<br/>rubric cut to one line per move"]
        R --> J3["Model change:<br/>same rubric on Sonnet"]
        R --> N["Same turns rewritten as speech-to-text:<br/>no punctuation, numbers as words,<br/>fillers, some speakers swapped"]
        N --> J4["Baseline judge on noisy turns"]
        J1 & J2 & J3 & J4 --> A["Agreement with tutors' labels<br/>kappa with 95% intervals, per move"]
        A --> G["Regression gate<br/>fails a prompt or model change<br/>if agreement drops"]
        D --> O["Outcome check on all 595 dialogues:<br/>share of 'telling' turns vs<br/>did the student solve it alone"]
    end
    subgraph FOUND["What it found"]
        F1["Baseline agrees with tutors at kappa 0.45 on 4 moves,<br/>0.61 once focus and probing are merged"]
        F2["Most misses are one boundary: 16 of 25 turns tutors called<br/>'probing' ask for one specific number, which the rubric calls 'focus'"]
        F3["Gate caught the shorter prompt: kappa 0.45 to 0.31, FAIL"]
        F4["Sonnet: 15x the cost, same 3-way agreement (0.62 vs 0.61)"]
        F5["Speech-to-text style input did not lower agreement (0.49)"]
        F6["Dialogues with no telling: 95% solved alone;<br/>with some telling: 45 to 64%. Correlation, not cause"]
    end
    G --> F3
    A --> F1 --> F2
    A --> F4
    A --> F5
    O --> F6
```

## What it found

| Run | What changed | Kappa, 4 moves | Kappa, guide / tell / generic | Telling kappa | Gate | Cost per 1,000 turns |
|---|---|---|---|---|---|---|
| `v1_haiku` | baseline: full rubric, Claude Haiku 5.5 | 0.45 (0.33 to 0.58) | 0.61 (0.47 to 0.74) | 0.59 | PASS | $0.24 |
| `v2_short_prompt_haiku` | prompt change: rubric cut to one line per move | 0.31 (0.18 to 0.44) | 0.44 (0.28 to 0.58) | 0.54 | **FAIL** | $0.25 |
| `v1_sonnet` | model change: same rubric, Claude Sonnet 5.5 | 0.52 (0.39 to 0.64) | 0.62 (0.48 to 0.75) | 0.57 | PASS | $3.60 |
| `v1_haiku_asr_noise` | input change: same turns as speech-to-text output | 0.49 (0.37 to 0.61) | 0.63 (0.50 to 0.76) | 0.63 | PASS | $0.24 |

Kappa is Cohen's kappa between the judge and the tutor's own label, on 100 turns; brackets are 95% bootstrap
intervals. Costs are what the Claude Code CLI reported for these runs.

1. **The judge is usable for "did the tutor give it away", not yet for focus vs probing.** On the three-way
   split that matters for the outcome question (guide, tell, small talk) the baseline agrees with tutors at
   kappa 0.61, and catches 21 of 25 telling turns. On the four-way split it drops to 0.45, almost entirely
   because the judge rarely says "probing" (5 of 25).
2. **That gap is in the labels as much as the judge.** Of the 25 turns tutors labelled "probing", 16 ask for
   one specific quantity ("How much did he have before he spent $8 on snacks?"), which is "focus" by the
   rubric. Tutors used "probing" for any question; the rubric uses it for "explain your reasoning". Before
   tuning the prompt further, the definition needs agreeing with the people who will use the signal, and the
   reference set needs a second labeller so human-vs-human agreement is known. A judge cannot be held to a
   higher bar than the humans agree with each other.
3. **The gate did its job on a realistic edit.** Shortening the rubric to one line per move (the kind of change
   made to cut tokens) dropped kappa from 0.45 to 0.31; the gate failed it. The main damage: 11 of 25 small-talk
   turns became "probing", because the short prompt lost the rule that an opening "walk me through your
   solution" is small talk. The token saving it was meant to buy did not show up in cost ($0.25 vs $0.24).
4. **The bigger model was not worth it here.** Sonnet scored higher on the four-way split (0.52 vs 0.45, with
   overlapping intervals) but the same on the three-way split, at 15x the cost per turn.
5. **Speech-to-text style input did not hurt.** With punctuation gone, numbers written as words, fillers added
   and 15% of earlier speaker labels swapped, agreement stayed level (0.49 vs 0.45, within the noise of
   100 items). This is simulated text noise, not real audio transcripts; real ASR errors on numbers
   ("fifteen" heard as "fifty") would be the next test.
6. **Telling lines up with students not solving it alone.** Across all 595 labelled test dialogues:

   | Share of tutor turns that are telling | Dialogues | Solved alone | Tutor revealed answer | Not solved |
   |---|---|---|---|---|
   | none | 275 | 94.9% | 1.1% | 4.0% |
   | 1 to 25% | 174 | 58.6% | 26.4% | 14.9% |
   | 26 to 50% | 124 | 45.2% | 33.1% | 21.8% |
   | over 50% | 22 | 63.6% | 18.2% | 18.2% |

   This is a correlation. Tutors tell more when a student is stuck, so stuck students and telling go
   together whatever the effect of telling is. To find out whether telling less causes more students to solve
   alone, the test is an experiment: give one group of tutors a nudge (for example, a live prompt to ask a
   guiding question before revealing a step), keep a control group, and compare solved-alone rates and
   session retention between the groups.

Full per-move results and confusion tables: [`results/scorecard.md`](results/scorecard.md). Every
disagreement, with the turn text: `results/runs/<run>.json`.

## How to run it

Needs Python 3.13. Re-scoring the saved judge replies needs nothing else:

```
pip install -r requirements.txt
python -m pytest -q            # 13 tests
python run.py --replay         # re-scores results/raw/*, writes results/
python -m src.gate v1_haiku    # exit 0 = pass, 1 = agreement dropped
```

`python run.py` without `--replay` calls Claude for any batch that has no saved reply, through the
[Claude Code CLI](https://docs.claude.com/en/docs/claude-code) (`claude -p`), so it runs on a Claude Code
login with no API key in the repo. To test a new prompt or model: add a line to `RUNS` in `run.py`, run
`python run.py`, then `python -m src.gate <new run>`. The CI workflow (`.github/workflows/eval-gate.yml`) runs the tests, re-scores the saved
replies and gates the shipped judge, with no model calls and no key. It is set to run by hand; switching its
trigger to `push` makes it gate every change. The results here come from running those same commands locally.

## What is assumed, and what was cut

- **Human labels are the tutors' own, one label per turn.** MathDial has no second labeller on these turns,
  so human-vs-human agreement is unknown. The plan step "hand-label about 100 turns" was replaced by using
  these existing labels; a second labeller on the same 100 turns is the first thing to add.
- **The outcome is MathDial's "did the student solve it" field,** recorded by the tutor at the end of each
  dialogue. It stands in for the conversion, resolution and retention outcomes Nerdy would use.
- **One judge run per setting.** Run-to-run consistency of the same prompt (the "consistent" in the posting)
  was not measured; repeating each run three times is the next step.
- **Batches of 10 turns per call.** Each turn is shown with its problem and the conversation before it;
  batching keeps cost and time down but means turns in a batch can influence each other.
- **Nothing here is about Nerdy's actual transcripts, rubric or tooling.** The four moves come from MathDial's
  taxonomy, not from Nerdy.

## Files

| Path | What it is |
|---|---|
| `src/data.py` | parses dialogues, builds the stratified reference set |
| `src/noise.py` | seeded speech-to-text style noise |
| `src/judge.py` | batches turns, calls Claude, saves every raw reply |
| `src/metrics.py` | kappa, per-move agreement, bootstrap intervals, confusion |
| `src/gate.py` | the regression gate and its thresholds |
| `src/outcome.py` | telling share vs outcome |
| `prompts/` | the two judge prompts |
| `data/` | MathDial test split, the reference set, its noisy copy |
| `results/` | scorecard, per-run results, raw replies, gate baseline |
| `HOW-IT-WAS-BUILT.md` | steps to rebuild it, and where every number comes from |

Data: Macina et al., "MathDial: A Dialogue Tutoring Dataset with Rich Pedagogical Properties Grounded in
Math Reasoning Problems", Findings of EMNLP 2023, CC BY 4.0.
