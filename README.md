# VGPM-Bench

**Reuse or Adapt? Benchmarking Verified Procedural Memory under Task Shifts**  
Qianyu Xiang, Qingli Hu, Yicheng Ding, Lyu Niqi  
*WSDM 2027 Workshop on Contextual Intelligence for AI Agents (Context4Agents '27)*

## Overview

VGPM-Bench evaluates how LLM agents reuse and adapt **executable workflow graphs** stored as verified procedural memory under controlled requirement shifts. It pairs **100 execution-verified data-preparation workflows** with **300 controlled shifts** (unchanged `REUSE`, `ADD`, and `DELETE`) on fixed inputs under `Base` and `Clarified` wordings, separating end-to-end output delivery from execution-verified structural localization.

This repository provides the **prompt templates**, **task-level evaluation records**, and **offline analysis scripts** needed to reproduce all tables, figures, bootstrap intervals, and sensitivity checks reported in the paper—using only the Python 3.10+ standard library with no external dependencies or network access.

> **Scope note:** Running new model evaluations additionally requires the source workflows, task specifications, input bundles, and task-specific evaluators. The execution runtime and Pi-agent extension snapshot used in our execution-bound experiments are released separately in **[AgentGenome-VGPM-Bench](https://github.com/qianyuxiang-369/AgentGenome-VGPM-Bench)**. Raw PrepBench / Preppin' Data input files are not redistributed here (see [NOTICE.md](NOTICE.md)).

## Quick Start: Reproduce All Paper Results

Requirements: **Python 3.10+** (standard library only).

```bash
# Verify all stored summaries, tables, and statistics against task-level records
python3 -B scripts/verify_all.py --check

# Or regenerate every file under generated/ from scratch
python3 -B scripts/verify_all.py
```

Running `scripts/verify_all.py --check` executes all six verification stages:
1. `scripts/first_round.py` — initial evaluation, controlled A/B/C comparison, paired bootstrap intervals, exact sign-flip tests, anonymized dependency isomorphism, replay checks, and lexical overlap (`AUROC = 0.479`).
2. `scripts/reuse.py` — 100 source-graph topology statistics (735 business nodes, 727 internal port edges, 65 fan-in, 61 fan-out), bidirectional reuse behavior, and script-only business-node implementation changes (19.6% DeepSeek, 21.3% Qwen).
3. `scripts/maintenance.py` — 4,096 / 16,384 token follow-up pilot, 5-family patch composition (5/5 separate nodes vs. 2/5 inline), and 6-family direct two-report maintenance trials.
4. `scripts/sensitivity.py` — trailing-zero decimal formatting check across first-round submissions.
5. `scripts/robustness.py` — Table 5 sensitivity analysis (default, trailing zeros ignored, 14 additions excluded).
6. `scripts/tables.py` — LaTeX tables matching Tables 2, 3, and 4 in the paper.

## Repository Structure

```text
VGPM-Bench/
├── README.md           # Overview and reproduction instructions
├── LICENSE             # MIT (code) and CC-BY-4.0 (prompts and reduced data)
├── NOTICE.md           # Upstream PrepBench attribution and redistribution boundary
├── CITATION.cff        # Citation metadata
├── docs/
│   └── METHODS.md      # Data schemas, scoring rules, and statistical methodology
├── prompts/            # Shared task prompts (zh original + en translation) and condition additions
├── data/               # Reduced task-level CSV/JSON records for all reported analyses
├── scripts/            # Self-contained Python 3.10+ verification and table scripts
└── generated/          # Reproducible JSON summaries and LaTeX tables/figures
```

### Prompts & Runtime Note

The shared execution-bound task prompts (`prompts/baseline-task.zh.txt` and `prompts/baseline-followup.zh.txt`) are provided verbatim in Chinese as used in our experiments, alongside English translations (`*.en.txt`) matching Appendix A.2 of the paper. The `genome_*` tool names inside those prompts correspond to the sealed workflow-execution runtime and Pi-agent plugin released in **[AgentGenome-VGPM-Bench](https://github.com/qianyuxiang-369/AgentGenome-VGPM-Bench)** (derived from the MIT-licensed AgentGenome / GraphTree runtime, with the benchmark extensions `allow_graph_edit`, `eval_readonly`, and `genome_submit_run`).

## Citation

```bibtex
@inproceedings{xiang2027vgpmbench,
  title     = {Reuse or Adapt? Benchmarking Verified Procedural Memory under Task Shifts},
  author    = {Xiang, Qianyu and Hu, Qingli and Ding, Yicheng and Niqi, Lyu},
  booktitle = {WSDM 2027 Workshop on Contextual Intelligence for AI Agents (Context4Agents '27)},
  year      = {2027},
  address   = {Hong Kong, China}
}
```

## License

- Analysis and verification code (`scripts/`): **MIT License** (see [LICENSE](LICENSE)).
- Prompts, documentation, and reduced task-level evaluation records (`prompts/`, `data/`, `docs/`, `generated/`): **CC-BY-4.0**.
