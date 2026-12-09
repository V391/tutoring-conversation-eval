"""Run the Claude judge over the reference set, in batches, through the Claude Code CLI.

Every raw answer is saved under results/raw/<run>/ so a run can be re-scored ("replayed")
without calling the model again. That is what CI does: it has no API key.
"""
import json
import os
import re
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def render_item(item):
    lines = [f"ITEM {item['id']}", f"Problem: {item['question']}",
             f"Student's first solution: {item['student_incorrect_solution'].strip()}",
             "Conversation so far:"]
    if item["context"]:
        lines += [f"  {t['speaker'].capitalize()}: {t['text']}" for t in item["context"]]
    else:
        lines.append("  (none, this is the first turn)")
    lines.append(f"TARGET (tutor): {item['target']}")
    return "\n".join(lines)


def render_batch(items):
    return "\n\n".join(render_item(it) for it in items) + \
        f"\n\nLabel the TARGET turn of each of the {len(items)} items above."


def parse_answer(text):
    """Pull the JSON array out of the model's reply."""
    m = re.search(r"\[.*\]", text, re.S)
    if not m:
        raise ValueError("no JSON array in reply")
    return json.loads(m.group(0))


def call_claude(prompt_path, user_text, model, retries=2):
    """prompt_path is passed as a file: multi-line arguments do not survive the Windows .cmd shim."""
    exe = shutil.which("claude.cmd") or shutil.which("claude")
    if not exe:
        raise RuntimeError("Claude Code CLI not found; install it or replay saved results")
    env = dict(os.environ, CLAUDE_CODE_DISABLE_CLAUDE_MDS="1")
    cmd = [exe, "-p", "--model", model, "--setting-sources", "project", "--strict-mcp-config",
           "--tools", "", "--output-format", "json", "--system-prompt-file", str(prompt_path)]
    last = None
    for attempt in range(retries + 1):
        t0 = time.time()
        p = subprocess.run(cmd, input=user_text, capture_output=True, text=True, encoding="utf-8",
                           env=env, cwd=os.environ.get("TEMP", str(ROOT)), timeout=600)
        wall = time.time() - t0
        try:
            env_json = json.loads(p.stdout)
            if env_json.get("is_error"):
                raise RuntimeError(env_json.get("result"))
            parse_answer(env_json["result"])
            return {"result": env_json["result"], "cost_usd": env_json.get("total_cost_usd"),
                    "duration_ms": env_json.get("duration_ms"), "wall_s": round(wall, 2),
                    "usage": env_json.get("usage", {}), "model": model, "attempts": attempt + 1}
        except Exception as e:  # keep the real cause; retry, then fail loudly
            last = f"{type(e).__name__}: {e}; stderr={p.stderr[:300]}"
    raise RuntimeError(f"judge call failed after {retries + 1} tries: {last}")


def run_judge(items, run_name, prompt_file, model, batch_size=10, workers=4, replay=False):
    raw_dir = ROOT / "results" / "raw" / run_name
    raw_dir.mkdir(parents=True, exist_ok=True)
    prompt_path = ROOT / prompt_file
    batches = [items[i:i + batch_size] for i in range(0, len(items), batch_size)]

    def one(bi):
        path = raw_dir / f"batch_{bi:02d}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8", newline="\n"))
        if replay:
            raise FileNotFoundError(f"{path} missing; replay needs saved results")
        out = call_claude(prompt_path, render_batch(batches[bi]), model)
        out["ids"] = [it["id"] for it in batches[bi]]
        out["prompt_file"] = prompt_file
        path.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
        return out

    with ThreadPoolExecutor(max_workers=1 if replay else workers) as ex:
        outs = list(ex.map(one, range(len(batches))))

    labels, cost, wall = {}, 0.0, 0.0
    for out in outs:
        for row in parse_answer(out["result"]):
            labels[str(row.get("id"))] = row
        cost += out.get("cost_usd") or 0.0
        wall += out.get("wall_s") or 0.0
    return labels, {"cost_usd": round(cost, 5), "calls": len(outs), "wall_s": round(wall, 1),
                    "model": model, "prompt_file": prompt_file}
