# LLM as a Judge (v3)

A scientific, reproducible evaluation pipeline for measuring how well small local LLMs (e.g. Gemma 4 E2B / E4B via `llama.cpp`) perform as automated pairwise judges compared against human ground truth across **MT-Bench**, **RewardBench v1**, **RewardBench v2**, and **HelpSteer2-Preference**.

## Roadmap

- **V1**: End-to-end research pipeline on **MT-Bench Human Judgments** (pairwise evaluation, position consistency, position bias, length bias, Cohen's kappa).
- **V2**: Multi-benchmark support (**RewardBench v1**, **RewardBench v2**, **HelpSteer2-Preference**) with unified schema, stratified sampling, forced-choice vs. allow-tie policies, per-category breakdowns, and cross-benchmark summary reporting.
- **V3**: Local-only, read-only interactive web dashboard (`llm-judge dashboard`) for comparing runs, viewing benchmark breakdowns, inspecting pair-level disagreements/flips/parse failures, and diffing runs.

## Prerequisites

- Python 3.12+ and [`uv`](https://docs.astral.sh/uv/)
- [`llama.cpp`](https://github.com/ggml-org/llama.cpp) (`llama-server`) with a local GGUF model (e.g., Gemma 4 E2B or E4B)

## Quick Start

1. **Install dependencies:**
   ```bash
   uv sync
   ```

2. **Start `llama-server` with your model:**
   ```bash
   llama-server -m /path/to/gemma-4-e4b.gguf --port 8080 -ngl 99
   ```

3. **Prepare one or more benchmark datasets (deterministic & stratified):**
   ```bash
   uv run llm-judge prepare --benchmark mt-bench --limit 100 --seed 42
   uv run llm-judge prepare --benchmark rewardbench-v1 --limit 100 --seed 42
   uv run llm-judge prepare --benchmark rewardbench-v2 --limit 90 --seed 42
   uv run llm-judge prepare --benchmark helpsteer2 --limit 100 --seed 42
   ```

4. **Run the judge (resumable, evaluates both A/B and B/A orders; automatically applies forced-choice for RewardBench v1/v2 and allow-tie for MT-Bench/HelpSteer2):**
   ```bash
   uv run llm-judge run --name gemma4-e4b-mtbench --data data/mt_bench_sample.jsonl --base-url http://127.0.0.1:8080
   uv run llm-judge run --name gemma4-e4b-rb1 --data data/rewardbench_v1_sample.jsonl --base-url http://127.0.0.1:8080
   uv run llm-judge run --name gemma4-e4b-rb2 --data data/rewardbench_v2_sample.jsonl --base-url http://127.0.0.1:8080
   uv run llm-judge run --name gemma4-e4b-hs2 --data data/helpsteer2_sample.jsonl --base-url http://127.0.0.1:8080
   ```

5. **Compute metrics and generate per-run Markdown reports:**
   ```bash
   uv run llm-judge evaluate --run results/gemma4-e4b-mtbench/judgments.jsonl
   uv run llm-judge evaluate --run results/gemma4-e4b-rb1/judgments.jsonl
   uv run llm-judge evaluate --run results/gemma4-e4b-rb2/judgments.jsonl
   uv run llm-judge evaluate --run results/gemma4-e4b-hs2/judgments.jsonl
   ```

6. **Generate a cross-benchmark comparison summary:**
   ```bash
   uv run llm-judge summarize \
     --runs results/gemma4-e4b-mtbench/summary.json results/gemma4-e4b-rb1/summary.json results/gemma4-e4b-rb2/summary.json results/gemma4-e4b-hs2/summary.json \
     --output results/cross_benchmark_summary.md
   ```

7. **Launch the local read-only interactive dashboard (no Node.js or build step required):**
   ```bash
   uv run llm-judge dashboard --results-dir results/ --host 127.0.0.1 --port 8501
   ```
   Then open `http://127.0.0.1:8501` in your browser to compare evaluated runs, inspect per-benchmark breakdowns, filter pair-level human disagreements / position flips / parse failures, and diff two runs side-by-side. Pass `--data-dir data/` (default) so the pair inspector can also display full prompt and response text.

## Developer Commands

- `./play` — run a quick local end-to-end playtest against `http://127.0.0.1:8080`
- `./verify` — run static checks and the full pytest suite
- `./diagrams` — regenerate `DIAGRAMS/architecture.md` from source imports
- `./xray` — print a read-only structural and coupling report to stdout
