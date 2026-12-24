# LLM as a Judge (v2)

A scientific, reproducible evaluation pipeline for measuring how well small local LLMs (e.g. Gemma 4 E2B / E4B via `llama.cpp`) perform as automated judges compared against human ground truth.

## Roadmap

- **V1**: End-to-end research pipeline on **MT-Bench Human Judgments** (pairwise evaluation, position consistency, position bias, length bias, Cohen's kappa).
- **V2**: Add **RewardBench** and **HelpSteer2** benchmarks.
- **V3**: Interactive dashboard for comparing runs and inspecting disagreements.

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

3. **Prepare the MT-Bench dataset sample:**
   ```bash
   uv run llm-judge prepare --limit 100 --seed 42
   ```

4. **Run the judge (resumable, evaluates both A/B and B/A orders):**
   ```bash
   uv run llm-judge run --name gemma4-e4b --base-url http://127.0.0.1:8080
   ```

5. **Compute metrics and generate the report:**
   ```bash
   uv run llm-judge evaluate --run results/gemma4-e4b/judgments.jsonl
   ```

## Developer Commands

- `./play` — run a quick local end-to-end playtest against `http://127.0.0.1:8080`
- `./verify` — run static checks and the full pytest suite
- `./diagrams` — regenerate `DIAGRAMS/architecture.md` from source imports
- `./xray` — print a read-only structural and coupling report to stdout
