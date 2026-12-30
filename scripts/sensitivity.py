"""Recompute trailing-decimal-zero sensitivity checks across first-round submissions."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
GEN = ROOT / "generated"


def rows(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def index(name):
    items = rows(name)
    ix = {(x["batch"], x["task"], x["arm"]): x for x in items}
    assert len(items) == len(ix) == 900
    return ix


def main():
    t = index("attempts")
    f = index("format_flags")
    assert set(t) == set(f)
    for k, r in t.items():
        assert int(r["delivery"] or 0) == int(f[k]["reason"] == "pass")
        assert int(f[k]["alt"]) == int(f[k]["reason"] in ("pass", "fractional_zeros_only"))

    report = {}
    for model, batches in [("DeepSeek", ["D1"]), ("Qwen", ["Q1"])]:
        keep = [k for k in t if k[0] in batches]
        cases = {}
        for how in ("frozen", "zeros"):
            by_arm = {}
            for arm in "ABC":
                keys = [k for k in keep if k[2] == arm]
                accepted = [
                    k
                    for k in keys
                    if int(f[k]["alt"] if how == "zeros" else t[k]["delivery"])
                ]
                by_arm[arm] = dict(
                    n=len(keys),
                    delivery=len(accepted),
                    joint=sum(int(t[k]["original"]) for k in accepted),
                )
            ja, jb, jc = (by_arm[a]["joint"] for a in "ABC")
            n = by_arm["A"]["n"]
            by_arm.update(BA=round((jb - ja) * 100 / n, 2), CB=round((jc - jb) * 100 / n, 2))
            cases[how] = by_arm
        assert [cases["frozen"][a]["joint"] for a in "ABC"] == (
            [7, 21, 15] if model == "DeepSeek" else [6, 22, 14]
        )
        report[model] = cases

    report["first_round"] = dict(
        Counter(x["reason"] for x in f.values() if x["batch"] in ("D1", "Q1"))
    )
    assert report["first_round"]["fractional_zeros_only"] == 15
    text = json.dumps(report, indent=2, sort_keys=True) + "\n"
    target = GEN / "sensitivity.json"
    if "--check" in sys.argv:
        assert target.read_text(encoding="utf-8") == text
    else:
        GEN.mkdir(exist_ok=True)
        target.write_text(text, encoding="utf-8")
    print("OK [sensitivity]: first-round trailing-zero checks passed (15 delivery verdicts changed).")


if __name__ == "__main__":
    main()
