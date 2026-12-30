"""Portable subset of the frozen table generator. Only reads the reduced ledger."""

import csv
import io
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATE = HERE / "tables_figure2.tmpl"
MODELS = ("DeepSeek", "Qwen")
SIDES = ("reuse", "add", "del")
WORDINGS = ("Base", "Clarified")
CONDITIONS = (*WORDINGS, "free-empty", "free-catalog")
BEHAVIORS = ("reuse_as_is", "scripts_only", "structural", "invalid")
SEED = 20261121
DRAWS = 20000


def require(ok, description):
    if not ok:
        raise ValueError(description)


def parse(data):
    groups = defaultdict(dict)
    for r in csv.DictReader(io.StringIO(data.decode())):
        c, t = r["condition"], r["task"]
        require(t not in groups[c] and t.endswith("-" + r["side"]), (c, t))
        require(r["judge"] == ("central" if "free-" in c else "frozen"), c)
        for k in (
            "delivery",
            "valid",
            "qualified",
            "whole",
            "cost",
            "nodes",
            "r1",
            "r2",
        ):
            if r[k] != "":
                r[k] = int(r[k])
        if r["whole"] != "":
            r["joint"] = r["delivery"] * r["whole"]
        require(r["delivery"] <= r["valid"] and (not r["whole"] or r["valid"]), (c, t))
        groups[c][t] = r
    expected = {m + " " + w for m in MODELS for w in CONDITIONS} | {"LTA"}
    require(set(groups) == expected, "conditions")
    base = groups["DeepSeek Base"]
    q = {t for t, r in base.items() if r["qualified"]}
    require(
        Counter(r["side"] for r in base.values()) == dict.fromkeys(SIDES, 100),
        "side counts",
    )
    require(
        Counter(base[t]["side"] for t in q) == {"add": 62, "del": 13}, "qualification"
    )
    for c, rows in groups.items():
        require(set(rows) == (q if c == "LTA" else set(base)), c)
        ref = base if c.endswith(" Base") else groups["DeepSeek Clarified"]
        for t, r in rows.items():
            require(
                r["face"] == ref[t]["face"]
                and r["qualified"] == base[t]["qualified"],
                (c, t),
            )
            require((r["whole"] != "") == (t in q and r["judge"] == "frozen"), (c, t))
    return groups, q


def percentile(values, prob):
    index = (len(values) - 1) * prob
    lo = int(index)
    a, b = values[lo], values[min(lo + 1, len(values) - 1)]
    return round(a + (index - lo) * (b - a), 4)


def paired(base, changed, tasks, key):
    bins = defaultdict(list)
    for t in sorted(tasks):
        bins[t.split("-")[0]].append(changed[t][key] - base[t][key])
    units = [(sum(v), len(v)) for v in bins.values()]
    rng = random.Random(SEED)
    draws = []
    for _ in range(DRAWS):
        sums, ns = zip(*rng.choices(units, k=len(units)))
        draws.append(100 * sum(sums) / sum(ns))
    draws.sort()
    changes = Counter(d for v in bins.values() for d in v)
    return {
        "gain": changes[1],
        "loss": changes[-1],
        "delta": 100 * (changes[1] - changes[-1]) / len(tasks),
        "ci": [percentile(draws, p) for p in (0.025, 0.975)],
        "families": len(units),
    }


def summarize(groups, q):
    rates = {}
    counts = {}
    retention = {}
    behavior = {}
    traces = {}
    wording = {}
    for c, rows in groups.items():
        if c != "LTA":
            rates[c] = [
                sum(r["delivery"] for r in rows.values() if r["side"] == s)
                for s in SIDES
            ]
        if "free-" in c:
            traces[c] = sum(
                r["delivery"] and r["behavior"] == "used_genome_run"
                for r in rows.values()
            )
            continue
        counts[c] = {}
        for s in ("add", "del", "all"):
            selected = [rows[t] for t in q if s in ("all", rows[t]["side"])]
            counts[c][s] = [
                sum(r[k] for r in selected) for k in ("delivery", "whole", "joint")
            ]
        if c.endswith(" Clarified"):
            bins = Counter(r["behavior"] for r in rows.values())
            require(set(bins) <= set(BEHAVIORS), bins)
            behavior[c] = [bins[b] for b in BEHAVIORS]
            retention[c] = {}
            for s in (*SIDES, "all"):
                passed = [
                    r
                    for r in rows.values()
                    if r["delivery"] and s in ("all", r["side"])
                ]
                costs = sorted(r["cost"] for r in passed)
                retention[c][s] = {
                    "n": len(passed),
                    "cost_q1_median_q3": [
                        percentile(costs, p) for p in (0.25, 0.5, 0.75)
                    ],
                    **{k: sum(r[k] for r in passed) for k in ("nodes", "r1", "r2")},
                }
            wording[c] = paired(groups[c.split()[0] + " Base"], rows, rows, "delivery")
    changes = {}
    for label, k, s in [
        ("Delivery", "delivery", "all"),
        ("Whole", "whole", "all"),
        ("Joint", "joint", "all"),
        ("ADD joint", "joint", "add"),
        ("DELETE joint", "joint", "del"),
    ]:
        tasks = [t for t in q if s in ("all", groups["LTA"][t]["side"])]
        changes[label] = paired(groups["DeepSeek Clarified"], groups["LTA"], tasks, k)
    return {
        "table3": rates,
        "table4": retention,
        "table5": counts,
        "table6": changes,
        "figure2a": behavior,
        "wording": wording,
        "traced_passes": traces,
        "seed": SEED,
        "draws": DRAWS,
    }


def line(*fields):
    return " & ".join(map(str, fields)) + r" \\"


def table(label, caption, columns, rows, *, wide=False, note=""):
    env = "table*" if wide else "table"
    width = r"\textwidth" if wide else r"\columnwidth"
    parts = [
        r"\begin{" + env + "}[t]",
        r"\centering\normalsize",
        r"\setlength{\tabcolsep}{2pt}",
        r"\renewcommand{\arraystretch}{1.06}",
        r"\caption{" + caption + "}",
        r"\label{tab:" + label + "}",
        r"\begin{tabular*}{" + width + r"}{@{\extracolsep{\fill}}" + columns + "@{}}",
        r"\toprule",
        *rows,
        r"\bottomrule",
        r"\end{tabular*}",
    ]
    if note:
        parts.append(r"\par\smallskip{\normalsize\raggedright " + note + r"\par}")
    return "\n".join([*parts, r"\end{" + env + "}", ""])


def render(stats):
    by_model = ("DeepSeek V4.1 Flash", "Qwen3.8-Flash")
    rows = [
        line("", "", *(r"\multicolumn{4}{c}{\textbf{" + s + "}}" for s in by_model)),
        r"\cmidrule(lr){3-6}\cmidrule(lr){7-10}",
        line("Track", "Condition", *(["REUSE", "ADD", "DELETE", "Overall"] * 2)),
    ]
    labels = ["Base", "Clarified", "Empty catalog", "Populated catalog"]
    for ix, cond in enumerate(CONDITIONS):
        if ix % 2 == 0:
            rows.append(r"\midrule")
        title = {
            0: r"\multirow{2}{*}{Execution-bound}",
            2: r"\multirow{2}{*}{Free-answer}",
        }.get(ix, "")
        cells = []
        for m in MODELS:
            values = stats["table3"][m + " " + cond]
            cells.extend(f"{x:.1f}" for x in [*values, sum(values) / 3])
        rows.append(line(title, labels[ix], *cells))
    yield (
        "table3",
        table(
            "delivery",
            r"Delivery (\%) in the original batches, with 100 tasks per shift and 300 per condition.",
            "llcccccccc",
            rows,
            wide=True,
            note="Execution-bound results use the original task judges. Free-answer results use Clarified wording and central regrading. Compare conditions within each track.",
        ),
    )
    rows = [
        line("Shift", "Passes", "Cost", r"\(R_1\) (\%)", r"\(R_2\) (\%)"),
        r"\midrule",
    ]
    for model, title in zip(MODELS, by_model):
        block = stats["table4"][model + " Clarified"]
        rows.append(line(r"\multicolumn{5}{@{}l}{\textit{" + title + "}}"))
        for s, label in zip((*SIDES, "all"), ("REUSE", "ADD", "DELETE", "All")):
            r = block[s]
            lo, mid, hi = r["cost_q1_median_q3"]
            rows.append(
                line(
                    r"\quad " + label,
                    r["n"],
                    rf"\({mid:g}\,[{lo:g},{hi:g}]\)",
                    *(f"{100 * r[k] / r['nodes']:.1f}" for k in ("r1", "r2")),
                )
            )
        if model == "DeepSeek":
            rows.append(r"\addlinespace[3pt]")
    yield (
        "table4",
        table(
            "retention",
            "Edit cost and business-node retention on Clarified execution-bound passes.",
            "lcccc",
            rows,
            note=r"Cost gives median [quartiles]. Retention pools source business nodes by identity (\(R_1\)) and unchanged implementation (\(R_2\)).",
        ),
    )
    rows = [line("Condition", "ADD (62)", "DELETE (13)", "All (75)"), r"\midrule"]
    for model, title in zip(MODELS, by_model):
        rows.append(line(r"\multicolumn{4}{@{}l}{\textit{" + title + "}}"))
        for w in WORDINGS + (("LTA",) if model == "DeepSeek" else ()):
            counts = stats["table5"][w if w == "LTA" else model + " " + w]
            label = "Clarified + LTA" if w == "LTA" else w
            rows.append(
                line(
                    r"\quad " + label,
                    *("/".join(map(str, counts[s])) for s in ("add", "del", "all")),
                )
            )
        if model == "DeepSeek":
            rows.append(r"\addlinespace[3pt]")
    yield (
        "table5",
        table(
            "localization",
            "Initial evaluation passes on eligible edits. Cells give delivery / full localization / joint success.",
            "lccc",
            rows,
        ),
    )
    rows = [
        line("Outcome", "Gains", "Losses", r"\(\Delta\) (pp)", r"95\% CI (pp)"),
        r"\midrule",
    ]
    for label, changes in stats["table6"].items():
        lo, hi = changes["ci"]
        rows.append(
            line(
                label,
                changes["gain"],
                changes["loss"],
                f"{changes['delta']:.1f}",
                rf"\([{lo:.1f}, {hi:.1f}]\)",
            )
        )
    yield (
        "table6",
        table(
            "intervention",
            "DeepSeek with LTA versus direct editing on Clarified tasks. Gains and losses count paired task changes. Intervals resample source workflows.",
            "lcccc",
            rows,
        ),
    )
    fig = TEMPLATE.read_text()
    for m in MODELS:
        fig = fig.replace(
            "@" + m.upper() + "@",
            "/".join(map(str, stats["figure2a"][m + " Clarified"])),
        )
    pairs = []
    for m in MODELS:
        for w in WORDINGS:
            d, h, _ = stats["table5"][m + " " + w]["all"]
            pairs.append(f"{w}/{-1 - len(pairs) * 0.5:.1f}/{d}/{h}")
    yield "figure2", fig.replace("@PAIRS@", ", ".join(pairs))
