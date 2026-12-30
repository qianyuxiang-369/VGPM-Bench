"""Rebuild Table 5 sensitivity analyses from matched first-round records."""

import json
from collections import defaultdict
from build import GEN, read, save

assert __debug__


def summary(name):
    return json.loads((GEN / (name + ".json")).read_text(encoding="utf-8"))


def main():
    attempts = read("attempts")
    alt = {(x["batch"], x["task"], x["arm"]): int(x["alt"]) for x in read("format_flags")}
    flags = {x["task"] for x in read("flag_reasons")}
    assert len(attempts) == len(alt) == 900 and len(flags) == 14

    sensitivity = summary("sensitivity")
    rev = summary("revision")
    res = {}
    policies = ("frozen", "zeros", "exclude14")
    for model, batches in [("DeepSeek", ["D1"]), ("Qwen", ["Q1"])]:
        group = [x for x in attempts if x["batch"] in batches]
        incomplete = {x["task"] for x in group if not x["delivery"]}
        assert not incomplete
        res[model] = {}
        for key in policies:
            excluded = flags if key == "exclude14" else set()
            panel = defaultdict(dict)
            for x in group:
                bt, task, arm = x["batch"], x["task"], x["arm"]
                if task in excluded | incomplete:
                    continue
                row = dict(x)
                if key == "zeros":
                    row["delivery"] = alt[(bt, task, arm)]
                panel[(task, bt)][arm] = row
            assert len(panel) == (75 - len(excluded)) * len(batches) and all(
                set(g) == set("ABC") for g in panel.values()
            )
            counts = [
                sum(int(g[k]["delivery"]) * int(g[k]["original"]) for g in panel.values())
                for k in "ABC"
            ]
            n = len(panel)
            aa, bb, cc = counts
            effect = {"n": n, "ABC": counts, "BA": 100 * (bb - aa) / n, "CB": 100 * (cc - bb) / n}
            if key in sensitivity[model]:
                q = sensitivity[model][key]
                assert [q[k]["joint"] for k in "ABC"] == counts
                assert all(round(effect[c], 2) == q[c] for c in ["BA", "CB"])
            elif key == "exclude14":
                assert [n] + counts == rev["controlled_comparison"][model]["excluding14_n_A_B_C"]
            res[model][key] = effect

    labels = {
        "frozen": "Default",
        "zeros": "Ignore trailing decimal zeros",
        "exclude14": "Exclude 14 additions",
    }
    table = r"""\begin{center}
\begin{minipage}{\columnwidth}
\captionsetup{hypcap=false}
\captionof{table}{Sensitivity of first-round joint success. Each row gives differences in percentage points on $n$ tasks per condition under default structural scoring.}\label{tab:robust}
\centering
\setlength{\tabcolsep}{2pt}
\begin{tabular*}{\columnwidth}{@{\extracolsep{\fill}}lrrr@{}}
\toprule
Analysis & $n$ & Graph ($B-A$) & Plan ($C-B$) \\
"""
    for model, block in res.items():
        table += r"\midrule" + "\n" + r"\multicolumn{4}{@{}l}{\textit{" + model + r"}} \\" + "\n"
        for key in labels:
            rec = block[key]
            table += (
                labels[key]
                + r" & %s & $%+.1f$ & $%+.1f$ \\" % (rec["n"], rec["BA"], rec["CB"])
                + "\n"
            )
    table += r"""\bottomrule
\end{tabular*}
\end{minipage}
\end{center}
"""
    save("robustness.json", json.dumps(res, indent=2, sort_keys=True) + "\n")
    save("robustness.tex", table)
    print("OK [robustness]: Table 5 sensitivity analyses verified.")


if __name__ == "__main__":
    main()
