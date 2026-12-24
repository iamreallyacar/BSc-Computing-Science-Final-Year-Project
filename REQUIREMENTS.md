# Requirements

## Goal
Build a barebone, reproducible, local-only research pipeline that evaluates how well a small local LLM (fitting within 6GB VRAM, served via an already-running `llama.cpp` server) performs as a pairwise LLM-as-a-Judge against pre-annotated human ground truth from the MT-Bench Human Judgments benchmark. Anyone who clones the repository and runs `llama-server` locally must be able to run the full pipeline from start to finish and produce a Markdown evaluation report.

## Non-Goals
- **No manual human annotation:** All ground-truth labels come from the existing MT-Bench Human Judgments dataset.
- **No additional benchmarks (v1):** RewardBench, HelpSteer2, and custom datasets are deferred to v2.
- **No cloud or remote LLM APIs:** Strictly local `llama.cpp` (`llama-server`) endpoints only.
- **No `llama-server` process management:** The user starts `llama-server` independently and supplies its URL to the pipeline.
- **No interactive dashboard or web UI (v1):** Deferred to v3.
- **No prompt-tuning, fine-tuning, or multi-judge ensembles:** v1 evaluates a single judge model per run with a fixed pairwise prompt.

## v1

### Slice 1 — Dataset Preparation
- [x] A single CLI command downloads and prepares the MT-Bench Human Judgments dataset into a local dataset file.
- [x] Both Turn 1 and Turn 2 pairwise comparisons are included (preserving prior conversation context for Turn 2), with human ground-truth labels (`A`, `B`, or `Tie`).
- [x] Multiple human annotations for the same pair are aggregated by majority vote; pairs with no clear majority are excluded.
- [x] The user can optionally limit the number of pairs and specify a random seed so that repeated runs with the same seed and limit produce the exact same dataset.
- [x] If no limit is given, all valid deduplicated pairs across both turns are included.
- [x] The command reports how many pairs were prepared and where the dataset was saved.

### Slice 2 — Running the Local Judge
- [x] A single CLI command accepts a run name, the prepared dataset, and the base URL of a running `llama-server`.
- [x] Before starting, the command verifies that the `llama-server` endpoint is reachable and fails with a clear error message if it is not.
- [x] For every pair in the dataset, the judge evaluates both orders: `(A, B)` and `(B, A)` so position consistency and position bias can be measured.
- [x] Each judgment records the pair identifier, presentation order, raw model output, parsed verdict (`A`, `B`, `Tie`, or `invalid` on parse failure), and run metadata (model identifier, seed/sampling settings, timestamp).
- [x] Unparseable or refused model outputs are recorded explicitly as parse failures without crashing the run.
- [x] Progress is saved incrementally to disk so that interrupting and re-running the same command resumes from where it left off without re-judging already-completed items.
- [x] The command displays clear progress and exits cleanly once all pairs have been judged in both orders.

### Slice 3 — Evaluation Metrics & Markdown Report
- [ ] A single CLI command reads a run's saved judgments and computes all required metrics against human ground truth:
  - **Human agreement** (accuracy against human ground truth, both overall and on position-consistent pairs)
  - **Cohen's kappa** (chance-corrected agreement with human ground truth)
  - **Position consistency** (rate at which the judge gives the same logical verdict across `A/B` and `B/A` orders)
  - **Position bias** (tendency to favor the first-presented vs. second-presented response)
  - **Length bias** (tendency to favor the longer response vs. human ground truth)
  - **Parse-failure rate** (count and percentage of judgments that could not be parsed into a valid verdict)
- [ ] The command writes a self-contained Markdown report summarizing the run configuration, dataset size, and all computed metrics.
- [ ] The command prints the report path (and key summary metrics) to the terminal.
- [ ] Running evaluation on a missing, empty, or corrupted judgments file fails with a clear, actionable error message.

### Slice 4 — End-to-End Reproducibility
- [ ] A fresh clone can install dependencies, prepare the dataset, run the judge against a local `llama-server`, and generate the Markdown report using documented commands.
- [ ] Re-running dataset preparation with the same seed and limit produces identical inputs.
- [ ] Re-running evaluation on the same judgments file produces identical metrics and report output.
