"""Offline table rebuild and paired inference utilities. Standard library only (Python 3.10+)."""

from pathlib import Path
import csv
import random
import sys
from collections import Counter, defaultdict
import history

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
GEN = ROOT / "generated"
assert __debug__


def read(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def save(name, text):
    target = GEN / name
    if "--check" in sys.argv:
        assert target.read_text(encoding="utf-8") == text, name
    else:
        GEN.mkdir(exist_ok=True)
        target.write_text(text, encoding="utf-8")


def contrast(panel, policy, left, right):
    groups = defaultdict(list)
    for (task, _), cell in sorted(panel.items()):
        groups[task.split("-")[0]].append(joint(cell[left], policy) - joint(cell[right], policy))
    items = [(len(v), sum(v)) for v in groups.values()]
    obs = sum(total for _, total in items)
    pmf = Counter({0: 1})
    for _, total in items:
        if not total:
            continue
        nxt = Counter()
        for k, w in pmf.items():
            nxt[k + total] += w
            nxt[k - total] += w
        pmf = nxt
    p_val = sum(w for k, w in pmf.items() if abs(k) >= abs(obs)) / sum(pmf.values())
    rng = random.Random(20261121)
    draws = []
    for _ in range(20000):
        den, vals = zip(*rng.choices(items, k=len(items)))
        draws.append(100 * sum(vals) / sum(den))
    draws.sort()
    lo, hi = [history.percentile(draws, q) for q in (0.025, 0.975)]
    return [round(100 * obs / len(panel), 4), lo, hi, p_val]


def fmt(x):
    return "$%+.1f\\ [%.1f,%.1f]$" % tuple(x[:3])


def joint(row, policy):
    return int(row["delivery"]) * int(row[policy])
