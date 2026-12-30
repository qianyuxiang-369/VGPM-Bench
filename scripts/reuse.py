"""Rebuild the source-graph and reuse summaries for Sections 4.1 and 5.2."""

import json
from statistics import median
from build import read, save


def check(ok, label):
    if not ok:
        raise ValueError(label)


def source_stats(ledger):
    graphs = read("source_graphs")
    sources = {r["task"].rsplit("-", 1)[0] for r in ledger}
    check(
        len(graphs) == len(sources) == 100 and {g["source"] for g in graphs} == sources,
        "source family coverage",
    )
    stats = {"families": len(graphs)}
    for key in ("non_root", "business", "edges"):
        v = [int(g[key]) for g in graphs]
        stats[key] = dict(total=sum(v), median=median(v), minimum=min(v), maximum=max(v))
    for key, distinct in (("max_in", "max_predecessors"), ("max_out", "max_successors")):
        check(all(int(g[key]) >= int(g[distinct]) for g in graphs), key)
        stats[key + "_above_one"] = sum(int(g[key]) > 1 for g in graphs)
        stats[distinct + "_above_one"] = sum(int(g[distinct]) > 1 for g in graphs)
    check(
        [
            stats["business"]["total"],
            stats["business"]["median"],
            stats["business"]["minimum"],
            stats["business"]["maximum"],
            stats["edges"]["total"],
            stats["max_in_above_one"],
            stats["max_out_above_one"],
        ]
        == [735, 7, 5, 11, 727, 65, 61],
        "Section 4.1",
    )
    return stats


def fraction(n, d):
    return {"count": n, "denominator": d, "percent": round(100 * n / d, 1)}


def model_stats(ledger, model):
    panel = [r for r in ledger if r["condition"] == model + " Clarified"]
    check(len(panel) == len({r["task"] for r in panel}) == 300, model)
    for r in panel:
        check(
            r["judge"] == "frozen"
            and (
                (r["valid"] == "1" and r["behavior"] in ("reuse_as_is", "scripts_only", "structural"))
                or (r["valid"] == "0" and r["behavior"] == "invalid")
            ),
            r["task"],
        )
    reuse = [r for r in panel if r["valid"] == "1" and r["side"] == "reuse"]
    edit = [r for r in panel if r["valid"] == "1" and r["side"] in ("add", "del")]
    missed = sum(r["behavior"] == "reuse_as_is" for r in edit)
    changed = sum(r["behavior"] != "reuse_as_is" for r in reuse)
    passed = [r for r in edit if r["delivery"] == "1" and r["side"] == "add"]
    subset = [r for r in passed if r["behavior"] == "scripts_only"]
    check(
        all(0 <= int(r["r2"]) <= int(r["r1"]) == int(r["nodes"]) for r in subset),
        "script-only retention",
    )
    n = sum(int(r["nodes"]) for r in subset)
    diff = sum(int(r["r1"]) - int(r["r2"]) for r in subset)
    expected = {
        "DeepSeek": (15, 197, 15, 99, 58, 67, 84, 429),
        "Qwen": (47, 197, 7, 98, 33, 53, 51, 239),
    }
    check(
        (missed, len(edit), changed, len(reuse), len(subset), len(passed), diff, n)
        == expected[model],
        "Section 5.2, " + model,
    )
    return {
        "unchanged_when_edit_needed": fraction(missed, len(edit)),
        "changed_when_reuse_sufficient": fraction(changed, len(reuse)),
        "scripts_only_among_delivered_additions": fraction(len(subset), len(passed)),
        "changed_business_node_implementations_in_subset": fraction(diff, n),
        "subset_tasks": sorted(r["task"] for r in subset),
    }


def main():
    ledger = read("history")
    result = {m: model_stats(ledger, m) for m in ("DeepSeek", "Qwen")}
    result["source_graphs"] = source_stats(ledger)
    save("reuse.json", json.dumps(result, indent=2, sort_keys=True) + "\n")
    print("OK [reuse]: verified 100 graphs, reuse decisions, and script-only node implementation counts.")


if __name__ == "__main__":
    main()
