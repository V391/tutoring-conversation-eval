"""Make a transcript look like speech-to-text output, deterministically (seeded per item).

What it does to the spoken turns (context and target), not to the written problem:
- lowercases and strips punctuation (ASR output has no reliable punctuation)
- writes numbers as words ("15" -> "fifteen"), which hides the arithmetic
- inserts fillers ("um", "uh", "you know")
- drops some short function words
- flips the speaker label on some earlier turns (speaker attribution errors)
"""
import random
import re

ONES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
        "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen"]
TENS = ["", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
FILLERS = ["um", "uh", "you know", "like"]
DROPPABLE = {"the", "a", "an", "of", "to", "and", "is", "so", "then", "that"}


def int_to_words(n):
    if n < 0:
        return "minus " + int_to_words(-n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("" if n % 10 == 0 else " " + ONES[n % 10])
    if n < 1000:
        rest = n % 100
        return ONES[n // 100] + " hundred" + ("" if rest == 0 else " " + int_to_words(rest))
    if n < 1_000_000:
        rest = n % 1000
        return int_to_words(n // 1000) + " thousand" + ("" if rest == 0 else " " + int_to_words(rest))
    return " ".join(ONES[int(c)] for c in str(n))


def number_to_words(token):
    token = token.replace(",", "")
    if "." in token:
        whole, _, frac = token.partition(".")
        return int_to_words(int(whole or 0)) + " point " + " ".join(ONES[int(c)] for c in frac)
    return int_to_words(int(token))


NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def asr_text(text, rng, filler_p=0.08, drop_p=0.06):
    text = NUM_RE.sub(lambda m: " " + number_to_words(m.group(0)) + " ", text)
    text = text.replace("$", " dollars ").replace("%", " percent ")
    text = re.sub(r"[=]", " equals ", text)
    text = re.sub(r"[+]", " plus ", text)
    text = re.sub(r"(?<=\s)[x*](?=\s)", " times ", text)
    text = re.sub(r"(?<=\s)/(?=\s)", " divided by ", text)
    text = re.sub(r"[^\w\s']", " ", text.lower())
    out = []
    for w in text.split():
        if w in DROPPABLE and rng.random() < drop_p:
            continue
        if rng.random() < filler_p:
            out.append(rng.choice(FILLERS))
        out.append(w)
    return " ".join(out)


def noisy_item(item, seed=11, flip_p=0.15):
    rng = random.Random(f"{seed}:{item['id']}")
    other = {"teacher": "student", "student": "teacher"}
    context = []
    for t in item["context"]:
        speaker = t["speaker"]
        if rng.random() < flip_p:
            speaker = other.get(speaker, speaker)
        context.append({"speaker": speaker, "text": asr_text(t["text"], rng)})
    out = dict(item)
    out["context"] = context
    out["target"] = asr_text(item["target"], rng)
    return out
