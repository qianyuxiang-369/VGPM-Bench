"""Recompute paired LTA, reuse, second-input, and anonymized dependency isomorphism checks."""

from collections import Counter
import csv

import history
from build import DATA

assert __debug__, "Keep Python assertions enabled."


def rows(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def keyed(name, *fields):
    records = rows(name)
    result = {tuple(x[k] for k in fields): x for x in records}
    assert len(result) == len(records), name
    return result


def structure(edges):
    # Root (0) and report identities (-1, -2, ...) are fixed; positive IDs are anonymous internal nodes.
    mult = Counter(map(tuple, edges))
    vertices = set(u for edge in mult for u in edge)
    assert 0 in vertices and min(vertices) < 0
    assert all(u >= 0 and v != 0 and u != v for u, v in mult)
    reachable = {u for u in vertices if u < 0}
    while True:
        sources = {u for u, v in mult if v in reachable}
        if sources <= reachable:
            break
        reachable |= sources
    assert vertices == reachable
    color = {
        u: (
            min(u, 1),
            sum(mult[u, v] for v in vertices),
            sum(mult[v, u] for v in vertices),
        )
        for u in vertices
    }
    return mult, color


def isomorphic(a, b):
    m, x = structure(a)
    n, y = structure(b)
    if Counter(x.values()) != Counter(y.values()):
        return False
    choices = {u: [v for v in y if y[v] == x[u]] for u in x}
    todo = sorted(x, key=lambda u: (len(choices[u]), u))
    mapping = {}

    def match(i):
        if i == len(todo):
            return True
        u = todo[i]
        for v in choices[u]:
            if v in mapping.values():
                continue
            if any(
                m[u, j] != n[v, k] or m[j, u] != n[k, v]
                for j, k in mapping.items()
            ):
                continue
            mapping[u] = v
            if match(i + 1):
                return True
            del mapping[u]
        return False

    return match(0)


def exact(values):
    dist = Counter({0: 1})
    for d in values:
        if not d:
            continue
        updated = Counter()
        for t, w in dist.items():
            updated[t + d] += w
            updated[t - d] += w
        dist = updated
    return sum(w for t, w in dist.items() if abs(t) >= abs(sum(values))) / sum(dist.values())


def initial_evaluation(groups, eligible):
    base, lta = groups["DeepSeek Clarified"], groups["LTA"]
    report = {}
    for key in ("delivery", "whole", "joint"):
        cells = history.paired(base, lta, eligible, key)
        by_source = Counter()
        for t in eligible:
            by_source[t.split("-")[0]] += lta[t][key] - base[t][key]
        assert len(by_source) == cells["families"] == 67
        cells["p"] = exact(list(by_source.values()))
        cells["counts"] = [sum(g[t][key] for t in eligible) for g in (base, lta)]
        report[key] = cells
    assert [x["counts"] for x in report.values()] == [[57, 57], [4, 21], [4, 19]]
    assert [(x["gain"], x["loss"]) for x in report.values()] == [(3, 3), (18, 1), (16, 1)]
    assert all(report[k]["p"] < 0.001 for k in ("whole", "joint"))
    assert report["delivery"]["p"] == 1
    assert [[round(n, 1) for n in report[k]["ci"]] for k in ("whole", "joint")] == [
        [13.9, 32.0],
        [11.7, 28.8],
    ]

    for model, values in [
        ("DeepSeek", [15, 99, 15, 197, 45, 22]),
        ("Qwen", [7, 98, 47, 197, 40, 13]),
    ]:
        g = groups[model + " Clarified"]
        reuse = [x for x in g.values() if x["side"] == "reuse" and x["valid"]]
        edit = [x for x in g.values() if x["side"] != "reuse" and x["valid"]]
        additions = [
            sum(
                x["delivery"]
                for t, x in g.items()
                if x["side"] == "add" and (t in eligible) == flag
            )
            for flag in (True, False)
        ]
        check = dict(
            modified=sum(x["behavior"] != "reuse_as_is" for x in reuse),
            reusable=len(reuse),
            unchanged=sum(x["behavior"] == "reuse_as_is" for x in edit),
            edits=len(edit),
            eligible_add=additions[0],
            excluded_add=additions[1],
        )
        assert list(check.values()) == values
        report[model] = check

    second = keyed("second_input", "task", "arm")
    scripts = {
        t
        for t in eligible
        if base[t]["delivery"] and base[t]["behavior"] == "scripts_only"
    }
    paired = {t for t in scripts if lta[t]["joint"]}
    assert set(second) == {(t, "script") for t in scripts} | {(t, "lta") for t in paired}
    for (t, _), cell in second.items():
        assert cell["original"] == cell["subset"] in ("identical_rows", "order_only")
        if t in paired:
            assert cell["original"] == "identical_rows"
    report["second_input"] = dict(
        script_only=len(scripts),
        paired=len(paired),
        unpaired_order_only=sum(r["subset"] == "order_only" for r in second.values()),
    )
    assert list(report["second_input"].values()) == [46, 12, 4]
    return report
