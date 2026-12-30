"""Reproduce screening, replay, lexical overlap, rescoring, and wiring checks."""

from collections import Counter, defaultdict
from build import read, joint, contrast

assert __debug__


def keyed(name, *cols):
    rows = read(name)
    out = {tuple(r[c] for c in cols): r for r in rows}
    assert len(out) == len(rows), name
    return out


def eligibility():
    sel = {r["task"] for r in read("selection") if r["qualified"] == "1"}
    probes = read("qualifying_probes")
    assert len(sel) == len(probes) == 75 and {r["task"] for r in probes} == sel
    result = {}
    for kind, expected in [("add", [62, 23, 16, 31]), ("del", [13, 5, 5, 12])]:
        pool = [r for r in probes if r["task"].endswith("-" + kind)]
        multi = [r for r in pool if int(r["segments"]) > 1]
        for r in pool:
            assert len(r["witnesses"].split(",")) == int(r["witness_count"]) > 0
        vals = [
            len(pool),
            len(multi),
            sum(r["witness_count"] == "1" for r in multi),
            sum(all(w.endswith("=partial") for w in r["witnesses"].split(",")) for r in pool),
        ]
        assert vals == expected
        result[kind] = dict(
            zip(["selected", "multi", "multi_single_probe", "partial_only"], vals)
        )
    assert sum(r["internal"] == "0" and r["compose"] == "1" for r in pool) == 12
    assert sum(r["internal"] == "1" for r in pool) == 1
    replay = keyed("replay_checks", "task")
    assert len(replay) == 300 and all(
        r["frozen"] == "expected_contrast" for r in replay.values()
    )
    stable = {t for (t,), r in replay.items() if r["overlay"] == "expected_contrast"}
    flagged = {r["task"] for r in read("flag_reasons")}
    assert len(stable) == 243 and len(sel & stable) == 62 and sel - stable == flagged - {"case_010-add"}
    result["eligible_replay"] = Counter(replay[(t,)]["overlay"] for t in sel)
    result["all_replay"] = Counter(x["overlay"] for x in replay.values())
    return result, sel


def initial_cohorts(sel):
    hist = keyed("history", "condition", "task")
    base = {t: r for (c, t), r in hist.items() if c == "DeepSeek Clarified"}
    assert len(base) == 300
    scripts = {
        t
        for t, r in base.items()
        if r["side"] != "reuse" and r["delivery"] == "1" and r["behavior"] == "scripts_only"
    }
    assert len(scripts) == 88 and len(scripts & sel) == 46
    assert sum(int(base[t]["delivery"]) for t in sel) == 57
    paired = {t for t in scripts & sel if joint(hist[("LTA", t)], "whole")}
    assert paired == {x["task"] for x in read("second_input") if x["arm"] == "lta"}
    assert len(paired) == 12 and sum(t.endswith("-add") for t in paired) == 10
    assert {x["task"] for x in read("second_input") if x["arm"] == "script"} == scripts & sel
    return dict(
        scripts_total=len(scripts),
        eligible_scripts=len(scripts & sel),
        matched=len(paired),
        paired_types=Counter(base[t]["side"] for t in paired),
    )


def rounds():
    records = read("attempts")
    out = {}
    for label, batches, size in [
        ("D1", ["D1"], 75),
        ("D2", ["D2"], 74),
        ("D3", ["D3"], 75),
        ("D23", ["D2", "D3"], 148),
        ("D123", ["D1", "D2", "D3"], 222),
        ("Q1", ["Q1"], 75),
    ]:
        rows = [r for r in records if r["batch"] in batches]
        missing = {r["task"] for r in rows if r["delivery"] == ""}
        panel = defaultdict(dict)
        for r in rows:
            if r["task"] not in missing:
                panel[(r["task"], r["round"])][r["arm"]] = r
        assert len(panel) == size and all(set(g) == set("ABC") for g in panel.values())
        subset = {}
        for side in ("all", "add", "del"):
            triplets = [g for g in panel.values() if side == "all" or g["A"]["side"] == side]
            subset[side] = dict(n=len(triplets))
            for k in "ABC":
                subset[side][k] = [
                    sum(int(g[k][metric]) for g in triplets)
                    for metric in ("delivery", "original")
                ] + [sum(joint(g[k], "original") for g in triplets)]
        out[label] = dict(
            counts=subset, **{c: contrast(panel, "original", *c) for c in ["CB", "BA", "CA"]}
        )
    return out


def lexical_overlap():
    by_task = keyed("lexical_overlap", "task")
    assert by_task.keys() == keyed("replay_checks", "task").keys()
    scores = {task: float(row["jaccard"]) for (task,), row in by_task.items()}
    assert all(0 <= s <= 1 for s in scores.values())
    reuse = [s for task, s in scores.items() if task.endswith("-reuse")]
    edits = [s for task, s in scores.items() if task.endswith(("-add", "-del"))]
    assert len(reuse) == 100 and len(edits) == 200
    pairs = len(reuse) * len(edits)
    wins = sum(x > y for x in reuse for y in edits)
    ties = sum(x == y for x in reuse for y in edits)
    auc = (wins + 0.5 * ties) / pairs
    add_higher = sum(
        s > scores[t.replace("-add", "-reuse")]
        for t, s in scores.items()
        if t.endswith("-add")
    )
    assert auc == 0.479125 and add_higher == 71
    return dict(
        positive_class="REUSE",
        n_pairs=pairs,
        wins=wins,
        ties=ties,
        auroc=auc,
        additions_above_matched_reuse=add_higher,
    )


def replay_summary(replay, selected):
    failed = {k for k, v in replay.items() if v["overlay"] == "reference_replay_failed"}
    edits = {k for k in replay if not k[0].endswith("-reuse")}
    assert len(failed) == 3 and failed <= edits
    completed = set(replay) - failed
    kept = {k for k in completed if replay[k]["overlay"] == "expected_contrast"}
    accepted = {
        k
        for k in completed & edits
        if replay[k]["overlay"]
        in ("source_accepted_on_adapt", "source_accepted_reference_rejected")
    }
    both_rejected = {
        k for k in completed & edits if replay[k]["overlay"] == "reference_rejected_on_adapt"
    }
    reuse_rejected = {
        k for k in completed if replay[k]["overlay"] == "source_rejected_on_reuse"
    }
    assert (len(completed), len(kept), len(completed - kept)) == (297, 243, 54)
    assert (len(edits & completed), len(accepted), len(both_rejected), len(reuse_rejected)) == (
        197,
        33,
        4,
        17,
    )
    eligible = {(t,) for t in selected}
    assert (
        len(eligible & kept),
        len((eligible & completed) - kept),
        len(eligible & failed),
    ) == (62, 12, 1)
    return dict(
        complete_checks=len(completed),
        retained=len(kept),
        changed=len(completed - kept),
        reference_replay_failed=len(failed),
        complete_edits=len(completed & edits),
        source_accepted_complete_edits=len(accepted),
        both_rejected_edits=len(both_rejected),
        reuse_rejected=len(reuse_rejected),
        eligible_retained=len(eligible & kept),
        eligible_changed=len((eligible & completed) - kept),
        eligible_failed=len(eligible & failed),
    )


def supplementary(selected):
    history = keyed("history", "condition", "task")
    alternate = keyed("rescoring", "condition", "task")
    assert history.keys() == alternate.keys()
    scores = defaultdict(Counter)
    for key, row in history.items():
        condition, task = key
        original, central = int(row["delivery"]), int(alternate[key]["alternate_delivery"])
        if row["judge"] == "central":
            original, central = central, original
        scores[condition].update(n=1, original=original, central=central)
        if condition in ("DeepSeek Clarified", "LTA") and task in selected:
            scores[condition].update(
                joint_original=original * int(row["whole"]),
                joint_central=central * int(row["whole"]),
            )
    for model, expected in [
        ("DeepSeek", [(169, 189), (244, 267), (191, 242), (224, 251)]),
        ("Qwen", [(171, 192), (216, 238), (206, 243), (239, 254)]),
    ]:
        for label, counts in zip(("Base", "Clarified", "free-empty", "free-catalog"), expected):
            c = scores[model + " " + label]
            assert c["n"] == 300 and (c["original"], c["central"]) == counts
    assert [scores[c]["joint_central"] for c in ("DeepSeek Clarified", "LTA")] == [4, 21]

    revisions = keyed("revised_answers", "task")
    revised = {task for task, in revisions}
    assert len(revised) == 25 and len(selected & revised) == 7
    replay = keyed("replay_checks", "task")
    assert revisions.keys() <= replay.keys()
    remaining = {task for task, in replay} - revised
    outcomes = Counter(replay[(t,)]["overlay"] for t in remaining)
    assert outcomes == Counter(
        expected_contrast=236, source_accepted_on_adapt=22, source_rejected_on_reuse=17
    )
    panel = keyed("attempts", "batch", "task", "arm")
    filtered = {
        "n_initial": len(remaining),
        "n_controlled": len(selected - revised),
        "replay": outcomes,
    }
    for model, batch, delivery, original, strict in [
        ("DeepSeek", "D1", [169, 243], [7, 21], [4, 4]),
        ("Qwen", "Q1", [171, 215], [6, 22], [2, 14]),
    ]:
        result = {
            "delivery_base_clarified": [
                sum(int(history[(model + " " + label, t)]["delivery"]) for t in remaining)
                for label in ("Base", "Clarified")
            ]
        }
        for policy in ("original", "strict"):
            result[policy + "_joint_AB"] = [
                sum(joint(panel[(batch, t, arm)], policy) for t in selected - revised)
                for arm in "AB"
            ]
        assert result["delivery_base_clarified"] == delivery
        assert result["original_joint_AB"] == original and result["strict_joint_AB"] == strict
        filtered[model] = result

    wiring = keyed("wiring", "task")
    internal = {
        r["task"]
        for r in read("selection")
        if r["internal"] == "1" and r["task"].endswith("-del")
    }
    assert {t for t, in wiring} == internal
    statuses = Counter(r["status"] for r in wiring.values())
    assert statuses == Counter(
        no_same_type_alternative=22,
        probe_execution_failed=14,
        reference_delivery_failed=1,
        reference_execution_failed=1,
        separating=13,
        output_preserving=6,
    )
    controls = {
        t for (t,), r in wiring.items() if r["status"] in ("separating", "output_preserving")
    }
    assert controls & selected == {"case_230-del"}
    return dict(
        lexical_overlap=lexical_overlap(),
        eligible_wiring_controls=sorted(controls & selected),
        reference_replay=replay_summary(replay, selected),
        rescoring=scores,
        excluding_revisions=filtered,
        wiring=statuses,
    )
