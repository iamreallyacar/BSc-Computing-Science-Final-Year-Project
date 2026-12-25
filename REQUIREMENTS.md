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
- [x] A single CLI command reads a run's saved judgments and computes all required metrics against human ground truth:
  - **Human agreement** (accuracy against human ground truth, both overall and on position-consistent pairs)
  - **Cohen's kappa** (chance-corrected agreement with human ground truth)
  - **Position consistency** (rate at which the judge gives the same logical verdict across `A/B` and `B/A` orders)
  - **Position bias** (tendency to favor the first-presented vs. second-presented response)
  - **Length bias** (tendency to favor the longer response vs. human ground truth)
  - **Parse-failure rate** (count and percentage of judgments that could not be parsed into a valid verdict)
- [x] The command writes a self-contained Markdown report summarizing the run configuration, dataset size, and all computed metrics.
- [x] The command prints the report path (and key summary metrics) to the terminal.
- [x] Running evaluation on a missing, empty, or corrupted judgments file fails with a clear, actionable error message.

### Slice 4 — End-to-End Reproducibility
- [x] A fresh clone can install dependencies, prepare the dataset, run the judge against a local `llama-server`, and generate the Markdown report using documented commands.
- [x] Re-running dataset preparation with the same seed and limit produces identical inputs.
- [x] Re-running evaluation on the same judgments file produces identical metrics and report output.

## v2

### Goal (v2 Addendum)
Extend the local pairwise LLM-as-a-Judge pipeline beyond MT-Bench to evaluate small local models across **RewardBench v1**, **RewardBench v2**, and **HelpSteer2-Preference** using a unified dataset schema, stratified sampling, benchmark-appropriate tie policies, per-category breakdowns, and cross-benchmark summary reporting—while preserving V1's local-only, resumable, and reproducible design.

### Non-Goals (v2)
- **No custom dataset ingestion:** User-supplied local datasets are deferred beyond v2.
- **No pointwise or rubric-only scoring:** All benchmarks are evaluated via pairwise comparison.
- **No cloud APIs or `llama-server` process management:** Strictly local `llama-server` endpoints only.
- **No interactive dashboard or web UI:** Remains deferred to v3.
- **No prompt optimization, fine-tuning, or judge ensembles:** Single judge model and fixed prompt policy per run.

### Slice 1 — Unified Schema & Multi-Benchmark Dataset Preparation
- [x] Define a common prepared dataset schema (JSONL) shared across all benchmarks, including `benchmark`, `pair_id`, optional `group_id`, `category`, `metadata` (e.g., subset, preference strength), conversation context (single-turn or multi-turn), `response_a`, `response_b`, and `ground_truth` (`A`, `B`, or `Tie`).
- [x] Extend `llm-judge prepare` to accept `--benchmark` (`mt-bench`, `rewardbench-v1`, `rewardbench-v2`, `helpsteer2`).
- [x] **RewardBench v1 loader (`allenai/reward-bench`):** Downloads and normalizes pairs with deterministic seeded 50/50 A/B randomization of `chosen`/`rejected`, preserving core categories (`chat`, `chat-hard`, `safety`, `reasoning`) and subset metadata.
- [x] **RewardBench v2 loader (`allenai/reward-bench-2`):** Downloads and expands each 1-chosen / 3-rejected prompt into 3 pairwise comparisons sharing a `group_id`, with deterministic seeded 50/50 A/B randomization and category metadata preserved.
- [x] **HelpSteer2 loader (HelpSteer2-Preference):** Downloads and normalizes all preference pairs, mapping human preference strength (`-3` to `+3`) to `A` (`< 0`), `B` (`> 0`), or `Tie` (`0`) while preserving raw preference strength in `metadata`.
- [x] **Stratified subsampling:** When `--limit` and `--seed` are specified, sample deterministically and stratified across benchmark categories (keeping `group_id` prompts intact for RewardBench v2) so small local runs remain balanced across categories.
- [x] Existing MT-Bench preparation remains backward-compatible and reproducible with the same seed and limit.

### Slice 2 — Benchmark-Aware Judge Execution
- [x] `llm-judge run` works with any prepared dataset conforming to the unified schema and records `benchmark` and `prompt_policy` (`allow_tie` vs. `forced_choice`) in run metadata.
- [x] **Forced-choice mode for binary benchmarks:** RewardBench v1 and RewardBench v2 automatically use a forced-choice (`A` or `B` only) judge prompt and parser; MT-Bench and HelpSteer2 continue using the `A`/`B`/`Tie` prompt and parser.
- [x] Single-turn (RewardBench v1/v2, HelpSteer2) and multi-turn (MT-Bench) prompts render cleanly without empty turn placeholders.
- [x] Resumability, A/B + B/A order evaluation, and explicit parse-failure recording work identically across all benchmarks.

### Slice 3 — Benchmark-Aware Metrics & Cross-Benchmark Reporting
- [x] `llm-judge evaluate` computes all V1 core metrics (human agreement, position-consistent agreement, Cohen's kappa, position consistency, position bias, length bias, parse-failure rate) for any benchmark.
- [x] **Per-category & slice breakdowns:** The Markdown report automatically includes benchmark-specific tables when metadata is present:
  - **RewardBench v1:** Per-category accuracy (`Chat`, `Chat Hard`, `Safety`, `Reasoning`) and the category-averaged overall score.
  - **RewardBench v2:** Per-category pairwise accuracy, prompt-level accuracy (all 3 rejected beaten within a `group_id`), and category-averaged overall score.
  - **HelpSteer2:** Accuracy broken down by human preference strength (`±3`, `±2`, `±1`, `0`).
- [x] **Cross-benchmark summary report:** A single CLI command (e.g., `llm-judge summarize --runs ...`) aggregates multiple evaluated runs into a unified Markdown comparison table across benchmarks and models.

### Slice 4 — End-to-End Reproducibility & Verification
- [x] A fresh clone can prepare, run, evaluate, and summarize MT-Bench, RewardBench v1, RewardBench v2, and HelpSteer2 using documented CLI commands.
- [x] Re-running `prepare` with the same `--benchmark`, `--seed`, and `--limit` produces byte-identical datasets (including seeded A/B randomization).
- [x] `./verify` covers all loaders, schema validation, stratified sampling, forced-choice vs. tie-allowed parsing, and benchmark-specific metrics via offline unit tests.

## v3

### Goal (v3 Addendum)
Add a local-only, read-only interactive web dashboard (`llm-judge dashboard`) for comparing evaluated runs across models and benchmarks and inspecting pair-level judge disagreements, position flips, and parse failures—without requiring a separate frontend build toolchain or database.

### Non-Goals (v3)
- **No run execution or `llama-server` control from the UI:** The dashboard is strictly read-only over existing `results/` artifacts; preparing, running, and evaluating remain CLI commands.
- **No external database or cloud deployment:** Reads directly from local `results/` JSON/JSONL files and binds to `127.0.0.1` only.
- **No authentication, multi-user state, or live annotation editing:** Ground-truth labels and judgments are never mutated from the dashboard.
- **No Node.js runtime requirement:** The UI is served directly by the Python package using self-contained static assets.

### Slice 1 — Run Discovery & Local Read-Only API
- [x] A single CLI command (`llm-judge dashboard --results-dir results/ --host 127.0.0.1 --port 8501`) starts a local read-only web server and prints its URL.
- [x] The server discovers all evaluated runs under `--results-dir` (reading `summary.json` and `judgments.jsonl`), gracefully surfacing incomplete or corrupted run directories as warnings without crashing.
- [x] Exposes JSON endpoints to:
  - List discovered runs with their configuration and core metrics.
  - Fetch full metrics and benchmark-specific category/slice breakdowns for a single run.
  - Query and filter pair-level records (combining `A/B` and `B/A` judgments with prompt/response text and ground truth) with pagination.
- [x] Missing or empty `--results-dir` renders a clear empty state rather than failing with an unhandled error.

### Slice 2 — Cross-Run Comparison & Per-Run Breakdowns
- [x] Overview table comparing discovered runs side-by-side across model, benchmark, pair count, human agreement, position-consistent agreement, Cohen's kappa, position consistency, position bias, length bias, and parse-failure rate.
- [x] Interactive filtering by benchmark/model and sorting by any metric column.
- [x] Visual comparison charts for key metrics (accuracy / Cohen's kappa and position / length bias across runs).
- [x] Per-run detail view displaying benchmark-specific breakdowns when present (RewardBench v1/v2 categories, RewardBench v2 prompt-level accuracy, HelpSteer2 preference strength buckets).

### Slice 3 — Disagreement, Flip & Failure Inspector
- [x] Pair-level inspector for any selected run with quick filters for:
  - **Human disagreements** (judge verdict differs from human ground truth)
  - **Position flips** (conflicting logical verdicts between `A/B` and `B/A` orders)
  - **Parse failures** (either order recorded as `invalid`)
  - **Category / preference strength** (when present in metadata)
- [x] Detail view for a selected pair showing the full conversation context (single-turn or multi-turn), Response A, Response B, human ground truth, and both `A/B` and `B/A` judge verdicts alongside their raw model outputs.
- [x] Run-vs-run diff view for two runs sharing the same dataset/pairs, highlighting pairs where one judge agreed with human ground truth and the other disagreed.

### Slice 4 — Self-Contained Packaging & Verification
- [x] Dashboard UI runs out of the box from a fresh `uv sync` with no external Node.js or build step required.
- [x] `./verify` tests run discovery, malformed/partial run resilience, API filtering/pagination, disagreement/flip classification, and run-vs-run diffing offline.
- [x] `README.md` documents how to launch and use `llm-judge dashboard`.
