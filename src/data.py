"""Parse MathDial conversations and build the reference set of labelled teacher turns."""
import json
import random
import re
from pathlib import Path

MOVES = ["focus", "probing", "telling", "generic"]
LABEL_RE = re.compile(r"^\((\w+)\)\s*")


def load_dialogues(path):
    """One dict per MathDial conversation."""
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def split_turns(conversation):
    """Turn the '|EOM|' string into [{speaker, move, text}]. move is None for student turns."""
    turns = []
    for raw in conversation.split("|EOM|"):
        raw = raw.strip()
        if not raw:
            continue
        speaker, _, rest = raw.partition(":")
        speaker = speaker.strip().lower()
        rest = rest.strip()
        move = None
        m = LABEL_RE.match(rest)
        if m:
            move = m.group(1).lower()
            rest = rest[m.end():].strip()
        turns.append({"speaker": speaker, "move": move, "text": rest})
    return turns


def build_reference_set(dialogues, per_move=25, seed=7):
    """Stratified sample: per_move teacher turns for each move, at most one turn per conversation,
    so no two items share a dialogue. Labels are kept apart from the text the judge sees."""
    rng = random.Random(seed)
    order = list(range(len(dialogues)))
    rng.shuffle(order)
    picked = {m: [] for m in MOVES}
    for di in order:
        d = dialogues[di]
        turns = split_turns(d["conversation"])
        candidates = [i for i, t in enumerate(turns) if t["speaker"] == "teacher" and t["move"] in MOVES]
        rng.shuffle(candidates)
        for ti in candidates:
            move = turns[ti]["move"]
            if len(picked[move]) < per_move:
                picked[move].append(_item(d, turns, ti, di))
                break
        if all(len(v) == per_move for v in picked.values()):
            break
    items = [it for m in MOVES for it in picked[m]]
    rng.shuffle(items)
    for n, it in enumerate(items, 1):
        it["id"] = f"t{n:03d}"
    return items


def _item(d, turns, ti, di):
    return {
        "dialogue_index": di,
        "qid": d["qid"],
        "turn_index": ti,
        "question": d["question"],
        "student_incorrect_solution": d["student_incorrect_solution"],
        "context": [{"speaker": t["speaker"], "text": t["text"]} for t in turns[:ti]],
        "target": turns[ti]["text"],
        "human_move": turns[ti]["move"],
    }


def write_jsonl(items, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]
