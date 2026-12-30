"""Generate paper Tables 2, 3, and 4 from verified task-level records."""

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
GEN = ROOT / "generated"
assert __debug__


def rows(name):
    with (DATA / (name + ".csv")).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def save(file_name, text):
    path = GEN / file_name
    if "--check" in sys.argv:
        assert path.read_text(encoding="utf-8") == text, file_name
    else:
        GEN.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")


def gen(name):
    return (GEN / (name + ".tex")).read_text(encoding="utf-8")


def main():
    hist, sel, dec = map(rows, ("history", "selection", "attempts"))
    assert (len(hist), len(sel), len(dec)) == (2475, 200, 900)
    eligible = {r["task"] for r in sel if r["qualified"] == "1"}
    assert len(eligible) == 75

    table2 = r"""\begin{table}[t]
\caption{Edits that met the counterexample criteria for structural scoring. All 200 edits count toward delivery.}\label{tab:screen}
\centering
\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrrr@{}}
\toprule
Edit shape & Tasks per type & ADD & DELETE \\
\midrule
"""
    for kind, title in [
        ("node", "Single step"),
        ("chain", "Chain"),
        ("multi", "Separate segments"),
        ("", "All"),
    ]:
        counts = []
        for op in ("add", "del"):
            subset = [
                x for x in sel if x["shape"].startswith("edit_" + op + "_") and x["shape"].endswith(kind)
            ]
            counts.append([len(subset), sum(r["task"] in eligible for r in subset)])
        assert counts[0][0] == counts[1][0]
        if not kind:
            table2 += "\\midrule\n"
        table2 += f"{title} & {counts[0][0]} & {counts[0][1]} & {counts[1][1]}" + r" \\" + "\n"
    save(
        "table2_screen.tex",
        table2
        + r"""\bottomrule
\end{tabular*}
\end{table}
""",
    )

    table3 = r"""\begin{table*}[t]
\caption{Counts under default structural scoring. \emph{Localized} counts runs with full structural credit. \emph{Both} counts runs that also delivered the requested files.}\label{tab:combined}
\centering\normalsize
\setlength{\tabcolsep}{3pt}
\renewcommand{\arraystretch}{1.09}
\begin{tabular*}{\textwidth}{@{\extracolsep{\fill}}llrrr rr rr@{}}
\toprule
& & \multicolumn{3}{c}{All eligible edits} & \multicolumn{2}{c}{Additions} & \multicolumn{2}{c}{Deletions} \\
\cmidrule(lr){3-5}\cmidrule(lr){6-7}\cmidrule(lr){8-9}
Model & Instructions & Delivered & Localized & Both & Localized & Both & Localized & Both \\
"""
    old = re.findall(r"(\d+)/(\d+)/(\d+)", gen("table5") + gen("arms"))
    seen = []
    for phase in ["init", "ctrl"]:
        if phase == "init":
            table3 += r"""\midrule
\multicolumn{9}{@{}l}{\makebox[0pt][l]{\emph{Initial evaluation. Each row covers 75 tasks, with 62 additions and 13 deletions.}}} \\
"""
        else:
            table3 += r"""\midrule
\multicolumn{9}{@{}l}{\makebox[0pt][l]{\emph{Controlled comparison. First round for each model on the same 75 edits (62 additions and 13 deletions).}}} \\
"""
        for model in ("DeepSeek", "Qwen"):
            if model == "Qwen":
                table3 += "\\addlinespace[3pt]\n"
            arms = (
                (["Base", "Clarified"] + (["LTA"] if model == "DeepSeek" else []))
                if phase == "init"
                else ["A", "B", "C"]
            )
            for arm in arms:
                if phase == "init":
                    group = [
                        x
                        for x in hist
                        if x["task"] in eligible
                        and x["condition"] == ("LTA" if arm == "LTA" else model + " " + arm)
                    ]
                else:
                    group = [
                        x
                        for x in dec
                        if x["arm"] == arm
                        and (
                            (model == "DeepSeek" and x["batch"] == "D1")
                            or (model == "Qwen" and x["batch"] == "Q1")
                        )
                    ]
                counts = []
                for op in ("", "add", "del"):
                    sub = [x for x in group if x["task"].endswith(op)]
                    delivered = [int(x["delivery"]) for x in sub]
                    located = [int(x["whole" if phase == "init" else "original"]) for x in sub]
                    counts.append(
                        tuple(
                            map(
                                str,
                                [
                                    sum(delivered),
                                    sum(located),
                                    sum(d * l for d, l in zip(delivered, located)),
                                ],
                            )
                        )
                    )
                    assert len(sub) == (75, 62, 13)[len(counts) - 1]
                if phase == "init":
                    seen.extend(counts[1:] + counts[:1])
                else:
                    for j in range(3):
                        assert (
                            counts[j]
                            == old[15 + (9 if model == "Qwen" else 0) + j * 3 + arms.index(arm)]
                        )
                armname = {
                    "LTA": "Clarified + LTA",
                    "A": "A. Free choice",
                    "B": "B. Graph edits",
                    "C": "C. Graph edits + plan",
                }.get(arm, arm)
                table3 += (
                    " & ".join(
                        [model if arm == arms[0] else "", armname]
                        + [*counts[0], *counts[1][1:], *counts[2][1:]]
                    )
                    + r" \\"
                    + "\n"
                )
    assert len(old) == 33 and seen == old[:15]
    save(
        "table3_outcomes.tex",
        table3
        + r"""\bottomrule
\end{tabular*}
\end{table*}
""",
    )
    save("table4_comparisons.tex", gen("effects"))
    print("OK [tables]: verified 99 table counts and generated Tables 2, 3, and 4.")


if __name__ == "__main__":
    main()
