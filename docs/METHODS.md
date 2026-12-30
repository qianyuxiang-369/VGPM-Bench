# VGPM-Bench · Data Schemas and Statistical Methods

This document summarizes the reduced task-level data files in `data/`, the scoring rules evaluated in the paper, and the offline statistical methods implemented in `scripts/`. All numbers in the paper can be verified offline with:

```bash
python3 -B scripts/verify_all.py --check
```

## 1. Source Workflows and Reuse Decisions

- `data/source_graphs.csv` summarizes the 100 distinct verified starting workflows (at least five business nodes each). Across the 100 graphs, there are 760 non-root nodes: 735 business nodes (median 7, range 5–11) and 25 support nodes, connected by 727 internal port edges. Fan-in (at least one node with ≥2 incoming internal edges) occurs in 65 graphs; fan-out (≥2 outgoing internal edges) occurs in 61 graphs.
- `data/history.csv` records task-level outcomes for the initial evaluation (`Base`, `Clarified`, `free-empty`, `free-catalog` across 300 tasks per model, plus `LTA` on the 75 structurally eligible edits for DeepSeek).
- **Reuse behavior (§5.2):** A run counts as unchanged reuse (`behavior = reuse_as_is`) only when both the graph structure and all node implementations are unchanged. Among classifiable Clarified execution-bound runs:
  - Left workflow unchanged when an edit was needed (`ADD` / `DELETE`): DeepSeek `15/197 (7.6%)`, Qwen `47/197 (23.9%)`.
  - Modified a workflow that already satisfied `REUSE`: DeepSeek `15/99 (15.2%)`, Qwen `7/98 (7.1%)`.
- **Edit cost and business-node retention:** For passing runs, `cost = ΔV + ΔE + N_impl` counts node/edge edits plus surviving nodes whose implementation changed. Pooling source business nodes on active delivery paths, `R1 = sum(r1) / sum(nodes)` measures surviving matched business nodes and `R2 = sum(r2) / sum(nodes)` additionally requires unchanged implementation.
- **Script-only additions (§5.2):** Among delivered `ADD` runs with `behavior = scripts_only`, DeepSeek modified `84/429 (19.6%)` business-node implementations across 58 runs, and Qwen modified `51/239 (21.3%)` across 33 runs.

## 2. Structural Screening, Replay, and Scoring Rules

- **Counterexample screening (`data/selection.csv`, `data/qualifying_probes.csv`):** Of 200 edit tasks, 75 qualified for structural scoring (62 `ADD`, 13 `DELETE`). Among 28 eligible multi-segment edits, 21 had a single qualifying counterexample; only 1 of 57 internal-rewiring deletions qualified (`case_230-del`), while the other 12 eligible deletions redirected report outputs.
- **Second-protocol replay (`data/replay_checks.csv`, `data/revised_answers.csv`, `data/rescoring.csv`):** Re-running source workflows unchanged and reference workflows with available script updates under a common output evaluator (normalizing dates/numbers and ignoring row order while retaining duplicates) and 25 revised reference answers yielded complete results on 297 of 300 tasks (3 reference workflows failed to replay). Of 297 complete tasks, 243 retained the intended source-versus-reference contrast (`62/75` eligible edits: 49 `ADD` and 13 `DELETE`). Rescoring the initial execution-bound submissions under the common evaluator yielded clarification delivery gains of `+26.0 pp` (DeepSeek) and `+15.3 pp` (Qwen). Excluding the 25 tasks with revised answers (`n = 275`) preserved delivery gains (`169 → 243` DeepSeek, `171 → 215` Qwen).
- **Structural rules (`data/attempts.csv`, `data/scoring_checks.csv`):**
  - *Default (`original`):* Allows an insertion exception when final files match the reference byte for byte and a new node executed.
  - *Withholding file-match credit:* Removes credit for insertions relying on the byte-equality exception (`B−A` joint success drops to `+12.0 pp` DeepSeek, `+14.7 pp` Qwen).
  - *Strict (`strict`):* Requires a default match, preserved identities and dependencies on retained active nodes, disjoint single-input/single-output insertion chains at specified positions, full removal of deleted nodes, and exact port bindings without the file-match exception.
  - *Strict with single-input port aliases (`strict_alias`):* Relaxes port names on single-input consumers while preserving their upstream producers (`B−A` rises from `0.0` to `+6.7 pp` for DeepSeek and stays `+16.0 pp` for Qwen).

## 3. Dependency Comparisons and Lexical Overlap

- **Anonymized dependency isomorphism (`data/pairs.csv`, `data/active_paths.json`, `data/examples.json`):** For paired `A`/`B` deliveries with byte-identical outputs (`55/56` DeepSeek, `50/54` Qwen), `scripts/revision.py` extracts active ancestors of declared report ports, fixes the input root (`0`) and report identities (negative IDs), and checks directed-multigraph isomorphism while ignoring internal node names, scripts, and port labels. Contributing step counts differ in `28/55` DeepSeek and `30/50` Qwen pairs; anonymized dependency graphs differ in `29/55` and `31/50` pairs.
- **Lexical overlap (`data/lexical_overlap.csv`):** Token-set Jaccard similarity between source requests and Clarified shifted requests (`[a-z0-9]+`, lowercased) yields `AUROC = 0.479125` with `REUSE` as the positive class, and `ADD` has higher overlap than matched `REUSE` in `71/100` source families.

## 4. Paired Statistical Inference and Sensitivity Checks

- **Clustered bootstrap and exact sign-flip tests (`scripts/build.py`, `scripts/first_round.py`):** Tasks sharing the same source workflow are resampled together as a cluster (`100` sources for 300 tasks; `67` sources for 75 eligible edits) across `20,000` percentile bootstrap draws (`seed = 20261121`), weighting tasks equally. Two-sided paired p-values enumerate exact sign flips across source clusters via discrete convolution without multiplicity adjustment.
- **Controlled comparison (`data/attempts.csv`, `data/plans.csv`):** Primary comparisons use the first round (`D1`, `Q1`) on the same 75 edits; two additional DeepSeek rounds (`D2`, `D3`) are summarized in `generated/rounds.json`. Missing or invalid submissions count as failures (`2/0/1` DeepSeek, `3/3/9` Qwen in round 1). All sessions are analyzed by assigned condition regardless of observed plan markers (`56/75` DeepSeek, `36/75` Qwen in `C`).
- **Sensitivity table (`data/format_flags.csv`, `data/flag_reasons.csv`, `scripts/robustness.py`):** Table 5 compares default joint-success contrasts against (i) ignoring redundant trailing fractional zeros (`15` delivery verdicts changed among `432` scorable submissions) and (ii) excluding `14` additions with ordering, reference, or input limitations (`n = 61`).

## 5. Wiring Controls and Maintenance Experiments

- **Wiring controls (`data/wiring.csv`):** Across 57 internal-rewiring deletions, redirecting the first eligible input to the nearest earlier same-type producer yielded 19 runnable misconnections with passing references; all 19 failed rewiring localization, 6 passed the common output evaluator, and 1 (`case_230-del`) belonged to the 75 structurally eligible edits.
- **Second input (`data/second_input.csv`):** Twelve DeepSeek Clarified script-only passes with matching jointly passing `LTA` revisions were evaluated on an 80% order-preserving row subsample of the largest CSV (`seed = 20261222`); both versions matched the updated reference rows in order on all 12 tasks.
- **Maintenance pilot (`data/maintenance_4096.csv`, `data/maintenance_16384.csv`, `data/requests.csv`):** Twelve `ADD` families (6 per source model) with inline and explicit revisions producing identical files on two inputs received two follow-up requests each at temperature 0 (`4,096` and `16,384` completion-token limits), scored by exact ordered cell equality on both inputs.
- **Patch composition and direct two-report updates (`data/composition.csv`, `data/joint.csv`, `data/joint_requests.csv`):** Combining independently passing parameter-change and grouped-report patches across 5 eligible families updated both reports in `5/5` explicit-node versions versus `2/5` inline versions. Direct single-request updates on all 6 parameter families passed on the same 5 workflows (`2/2` DeepSeek-sourced, `3/4` Qwen-sourced) for both implementations.
