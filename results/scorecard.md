# Scorecard

Reference set: 100 tutor turns from the MathDial test split, 25 per move, at most one turn per dialogue (seed 7). Written by `python run.py`. Intervals are 95% bootstrap intervals over the 100 items.

| Run | What changed | Accuracy | Kappa, 4 moves | Kappa, guide/tell/generic | Telling kappa | Gate | Cost per 1,000 turns |
|---|---|---|---|---|---|---|---|
| `v1_haiku` | baseline: full rubric, Haiku | 0.59 | 0.45 (0.33 to 0.58) | 0.61 (0.47 to 0.74) | 0.59 | PASS | $0.24 |
| `v2_short_prompt_haiku` | prompt change: rubric cut to one line per move | 0.48 | 0.31 (0.18 to 0.43) | 0.43 (0.28 to 0.58) | 0.54 | FAIL | $0.25 |
| `v1_sonnet` | model change: same prompt, Sonnet | 0.64 | 0.52 (0.39 to 0.64) | 0.62 (0.48 to 0.75) | 0.57 | PASS | $3.60 |
| `v1_haiku_asr_noise` | input change: same turns as speech-to-text output | 0.62 | 0.49 (0.37 to 0.61) | 0.63 (0.50 to 0.76) | 0.63 | PASS | $0.24 |

## `v1_haiku`

Per move (one-vs-rest):

| Move | Kappa | Precision | Recall | Human n | Judge n |
|---|---|---|---|---|---|
| focus | 0.31 | 0.441 | 0.6 | 25 | 34 |
| probing | 0.19 | 0.556 | 0.2 | 25 | 9 |
| telling | 0.59 | 0.618 | 0.84 | 25 | 34 |
| generic | 0.67 | 0.783 | 0.72 | 25 | 23 |

Confusion (rows human, columns judge):

| human \ judge | focus | probing | telling | generic | invalid |
|---|---|---|---|---|---|
| focus | 15 | 0 | 9 | 1 | 0 |
| probing | 16 | 5 | 2 | 2 | 0 |
| telling | 2 | 0 | 21 | 2 | 0 |
| generic | 1 | 4 | 2 | 18 | 0 |

## `v2_short_prompt_haiku`

Per move (one-vs-rest):

| Move | Kappa | Precision | Recall | Human n | Judge n |
|---|---|---|---|---|---|
| focus | 0.29 | 0.421 | 0.64 | 25 | 38 |
| probing | -0.09 | 0.143 | 0.08 | 25 | 14 |
| telling | 0.54 | 0.594 | 0.76 | 25 | 32 |
| generic | 0.42 | 0.688 | 0.44 | 25 | 16 |

Confusion (rows human, columns judge):

| human \ judge | focus | probing | telling | generic | invalid |
|---|---|---|---|---|---|
| focus | 16 | 1 | 8 | 0 | 0 |
| probing | 16 | 2 | 4 | 3 | 0 |
| telling | 4 | 0 | 19 | 2 | 0 |
| generic | 2 | 11 | 1 | 11 | 0 |

Gate failed: overall kappa 0.307 vs baseline 0.453 (drop 0.146 > 0.05)

## `v1_sonnet`

Per move (one-vs-rest):

| Move | Kappa | Precision | Recall | Human n | Judge n |
|---|---|---|---|---|---|
| focus | 0.43 | 0.556 | 0.6 | 25 | 27 |
| probing | 0.34 | 0.727 | 0.32 | 25 | 11 |
| telling | 0.57 | 0.579 | 0.88 | 25 | 38 |
| generic | 0.70 | 0.792 | 0.76 | 25 | 24 |

Confusion (rows human, columns judge):

| human \ judge | focus | probing | telling | generic | invalid |
|---|---|---|---|---|---|
| focus | 15 | 0 | 9 | 1 | 0 |
| probing | 11 | 8 | 4 | 2 | 0 |
| telling | 1 | 0 | 22 | 2 | 0 |
| generic | 0 | 3 | 3 | 19 | 0 |

## `v1_haiku_asr_noise`

Per move (one-vs-rest):

| Move | Kappa | Precision | Recall | Human n | Judge n |
|---|---|---|---|---|---|
| focus | 0.44 | 0.531 | 0.68 | 25 | 32 |
| probing | 0.14 | 0.5 | 0.16 | 25 | 8 |
| telling | 0.63 | 0.622 | 0.92 | 25 | 37 |
| generic | 0.67 | 0.783 | 0.72 | 25 | 23 |

Confusion (rows human, columns judge):

| human \ judge | focus | probing | telling | generic | invalid |
|---|---|---|---|---|---|
| focus | 17 | 0 | 7 | 1 | 0 |
| probing | 14 | 4 | 5 | 2 | 0 |
| telling | 0 | 0 | 23 | 2 | 0 |
| generic | 1 | 4 | 2 | 18 | 0 |

## Telling share vs outcome (all test dialogues, human labels)

| Share of tutor turns that are telling | Dialogues | Solved alone | Answer revealed | Not solved |
|---|---|---|---|---|
| no telling turns | 275 | 94.9% | 1.1% | 4.0% |
| 1-25% of tutor turns | 174 | 58.6% | 26.4% | 14.9% |
| 26-50% | 124 | 45.2% | 33.1% | 21.8% |
| over 50% | 22 | 63.6% | 18.2% | 18.2% |
