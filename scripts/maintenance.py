"""Offline maintenance statistics: follow-up pilot, patch composition, and direct two-report updates."""

import csv
import itertools
import json
import math
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
GEN = ROOT / "generated"


def quantile(x, p):
    pos = (len(x) - 1) * p
    return round(x[math.floor(pos)] * (1 - pos % 1) + x[math.ceil(pos)] * (pos % 1), 2)


def compare(rows):
    pairs = defaultdict(dict)
    for row in rows:
        assert int(row["both"]) == int(row["visible"]) * int(row["hidden"])
        assert row["version"] not in pairs[row["task"]]
        pairs[row["task"]][row["version"]] = int(row["both"])
    counts = Counter()
    groups = defaultdict(list)
    for task, pair in sorted(pairs.items()):
        a, b = pair["inline"], pair["explicit"]
        counts[["neither", "explicit_only", "inline_only", "both"][2 * a + b]] += 1
        groups[task.split("_")[0]].append(b - a)
    n = len(pairs)
    out = {key: counts[key] for key in ["both", "inline_only", "explicit_only", "neither"]}
    assert sum(out.values()) == n
    out["n"] = n
    for v in ["inline", "explicit"]:
        s = [row for row in rows if row["version"] == v]
        dual = [r for r in s if r["visible_kept"] != ""]
        kept = sum(int(r["visible_kept"]) * int(r["hidden_kept"]) for r in dual)
        changed = sum(int(r["visible_new"]) * int(r["hidden_new"]) for r in dual)

        def total(k):
            return sum(int(r[k]) for r in s)

        assert total("both") == out["both"] + out[v + "_only"]
        out[v] = dict(
            pass_both=total("both"),
            visible=total("visible"),
            derived=total("hidden"),
            length=sum(r["finish"] == "length" for r in s),
            empty=total("empty"),
            dual=len(dual),
            old_kept=kept,
            new_correct=changed,
            input_tokens=total("tokens_in"),
            output_tokens=total("tokens_out"),
            seconds=round(sum(float(r["seconds"]) for r in s), 3),
        )
    if n == 12:
        assert len(groups) == 6 and all(len(g) == 2 for g in groups.values())
        vals = [sum(v) for v in groups.values()]
        exact = [
            sum(v * sign for v, sign in zip(vals, signs))
            for signs in itertools.product((-1, 1), repeat=6)
        ]
        rng = random.Random(20261121)
        draws = sorted(100 * sum(rng.choices(vals, k=6)) / n for _ in range(20000))
        out.update(
            difference_pp=round(100 * sum(vals) / n, 2),
            family_deltas=dict(zip(groups, vals)),
            percentile95_pp=[quantile(draws, 0.025), quantile(draws, 0.975)],
            signflip_p=sum(abs(v) >= abs(sum(vals)) for v in exact) / len(exact),
            degenerate=len(set(vals)) == 1,
        )
    return out


def main():
    stats = {}
    keys = []
    for cap in ["4096", "16384"]:
        with (DATA / f"maintenance_{cap}.csv").open(encoding="utf-8", newline="") as f:
            rows = list(csv.DictReader(f))
        assert len(rows) == 48
        ids = [(r["index"], r["source"], r["task"], r["version"], r["batch"]) for r in rows]
        if keys:
            assert keys == ids
        keys = ids
        stats[cap] = {}
        for source in ["DeepSeek", "Qwen"]:
            s = [r for r in rows if r["source"] == source]
            assert len(s) == 24
            result = stats[cap][source] = {"all": compare(s)}
            for change in [
                "parameter_change",
                "operation_replacement",
                "branch_extension",
                "intermediate_reuse",
            ]:
                result[change] = compare([r for r in s if r["task"].endswith("_" + change)])

    with (DATA / "composition.csv").open(encoding="utf-8", newline="") as f:
        comps = list(csv.DictReader(f))
    excluded = [r for r in comps if r["excluded_sessions"]]
    assert len(excluded) == 1 and excluded[0]["family"] == "140"
    assert len(comps) == 21
    stats["composition"] = {}
    for source in ["DeepSeek", "Qwen"]:
        selected = [r for r in comps if r["source"] == source and not r["excluded_sessions"]]
        families = sorted(set(r["family"] for r in selected))
        good = {v: [] for v in ["inline", "explicit"]}
        for fam in families:
            evidence = [r for r in rows if r["task"][:3] == fam]
            assert len(evidence) == 4 and all(r["both"] == "1" for r in evidence)
            for v in good:
                pair = [r for r in selected if r["family"] == fam and r["version"] == v]
                assert len(pair) == 2 and {r["split"] for r in pair} == {"visible", "hidden"}
                for row in pair:
                    assert row["primary_ok"] == "1"
                    assert row["secondary_ok"] == row["in_secondary_path"]
                    assert (row["secondary_ok"] == "1") == (row["expected_sha"] == row["actual_sha"])
                    assert int(row["stale"]) + int(row["secondary_ok"]) == 1
                if all(r["secondary_ok"] == "1" for r in pair):
                    good[v].append(fam)
        stats["composition"][source] = dict(families=families, updated=good)

    with (DATA / "joint.csv").open(encoding="utf-8", newline="") as f:
        joint_rows = list(csv.DictReader(f))
    assert len(joint_rows) == 12 and {r["family"] for r in joint_rows} == {
        "105",
        "108",
        "140",
        "145",
        "159",
        "223",
    }
    with (DATA / "joint_requests.csv").open(encoding="utf-8", newline="") as f:
        assert len(list(csv.DictReader(f))) == 6
    with (DATA / "requests.csv").open(encoding="utf-8", newline="") as f:
        assert len(list(csv.DictReader(f))) == 24

    stats["direct"] = {}
    for model in ("DeepSeek", "Qwen"):
        stats["direct"][model] = {}
        for version in ("inline", "explicit"):
            cells = [r for r in joint_rows if r["source"] == model and r["version"] == version]
            assert len(cells) == len({r["family"] for r in cells}) == (2 if model == "DeepSeek" else 4)
            for r in cells:
                old = rows[int(r["index"]) - 1]
                assert (old["source"], old["task"], old["version"], old["both"]) == (
                    model,
                    r["family"] + "_intermediate_reuse",
                    version,
                    "1",
                )
                assert int(r["both"]) == int(r["hidden"]) * int(r["visible"])
            passed = {r["family"] for r in cells if int(r["both"])}
            expected = {"105", "223"} if model == "DeepSeek" else {"108", "145", "159"}
            assert passed == expected
            stats["direct"][model][version] = dict(
                n=len(cells),
                correct=len(passed),
                length=sum(r["finish"] == "length" for r in cells),
                passed_families=sorted(passed),
            )

    target = GEN / "maintenance.json"
    txt = json.dumps(stats, sort_keys=True, indent=2) + "\n"
    if "--check" in sys.argv:
        assert target.read_text(encoding="utf-8") == txt
    else:
        GEN.mkdir(exist_ok=True)
        target.write_text(txt, encoding="utf-8")
    print("OK [maintenance]: pilot token tables, 5-family composition (5/5 vs 2/5), and 6-family direct trials passed.")
    return stats


if __name__ == "__main__":
    main()
