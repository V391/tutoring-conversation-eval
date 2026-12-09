"""Agreement between the judge and the human labels."""
from collections import Counter


def cohen_kappa(a, b, labels=None):
    """Cohen's kappa for two equal-length label lists."""
    if len(a) != len(b) or not a:
        raise ValueError("need two non-empty lists of equal length")
    labels = labels or sorted(set(a) | set(b))
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[l] * cb[l] for l in labels) / (n * n)
    if expected == 1:
        return 1.0
    return (observed - expected) / (1 - expected)


def one_vs_rest_kappa(human, judge, label):
    return cohen_kappa([h == label for h in human], [j == label for j in judge], labels=[True, False])


def confusion(human, judge, labels):
    m = {h: {j: 0 for j in labels + ["invalid"]} for h in labels}
    for h, j in zip(human, judge):
        m[h][j if j in labels else "invalid"] += 1
    return m


COLLAPSE = {"focus": "guide", "probing": "guide", "telling": "tell", "generic": "generic"}


def collapse(moves):
    """focus and probing both guide without giving the answer away; merge them."""
    return [COLLAPSE.get(m, "invalid") for m in moves]


def bootstrap_kappa_ci(human, judge, labels, n_boot=2000, seed=0):
    """95% interval for kappa by resampling items with replacement."""
    import random
    rng = random.Random(seed)
    n = len(human)
    ks = []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        ks.append(cohen_kappa([human[i] for i in idx], [judge[i] for i in idx], labels))
    ks.sort()
    return [round(ks[int(0.025 * n_boot)], 3), round(ks[int(0.975 * n_boot) - 1], 3)]


def summarize(human, judge, labels):
    n = len(human)
    per_class = {}
    for l in labels:
        tp = sum(h == l and j == l for h, j in zip(human, judge))
        pred = sum(j == l for j in judge)
        true = sum(h == l for h in human)
        per_class[l] = {
            "kappa": round(one_vs_rest_kappa(human, judge, l), 3),
            "precision": round(tp / pred, 3) if pred else None,
            "recall": round(tp / true, 3) if true else None,
            "human_n": true,
            "judge_n": pred,
        }
    return {
        "n": n,
        "accuracy": round(sum(h == j for h, j in zip(human, judge)) / n, 3),
        "kappa": round(cohen_kappa(human, judge, labels + ["invalid"]), 3),
        "kappa_ci95": bootstrap_kappa_ci(human, judge, labels + ["invalid"]),
        "collapsed_3way": {
            "accuracy": round(sum(h == j for h, j in zip(collapse(human), collapse(judge))) / n, 3),
            "kappa": round(cohen_kappa(collapse(human), collapse(judge), ["guide", "tell", "generic", "invalid"]), 3),
            "kappa_ci95": bootstrap_kappa_ci(collapse(human), collapse(judge), ["guide", "tell", "generic", "invalid"]),
        },
        "invalid": sum(j not in labels for j in judge),
        "per_class": per_class,
        "confusion": confusion(human, judge, labels),
    }
