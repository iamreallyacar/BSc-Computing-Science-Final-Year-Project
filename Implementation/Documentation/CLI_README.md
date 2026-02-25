# CLI Documentation for LLM Evaluation Framework

This document outlines how to use the command-line interface (CLI) for the Automated LLM-as-a-Judge Evaluation Framework.

## Setup

Ensure you have your virtual environment activated and dependencies installed.

```bash
source code/venv/bin/activate
pip install -r code/requirements.txt
```

## Basic Usage

To run the full evaluation pipeline (load contexts -> generate questions -> generate answers -> evaluate):

```bash
python -m code.main
```

## Command Line Arguments

| Argument | Description | Default |
| :--- | :--- | :--- |
| `--limit <int>` | Overrides the number of questions to generate per context document. Useful for quick testing. | `None` (uses `config.py` default) |
| `--output <filename>` | Specifies the filename for the output CSV results. | `evaluation_results.csv` |
| `--question "<text>"` | **Manual Mode:** Input a single specific question instead of generating them. Requires `--context`. | `None` |
| `--context <path>` | **Manual Mode:** Path to the markdown file containing the context for the manual question. | `None` |
| `--fake` | **Testing Mode:** Uses random fake data instead of calling the LLM. Useful for quick pipeline verification without GPU usage. | `False` |

## Examples

### 1. Quick Test Run

Generate only 2 questions per context file to quickly verify the pipeline works.

```bash
python -m code.main --limit 2
```

### 2. Custom Output File

Save the results to a specific file.

```bash
python -m code.main --output "experiment_v2.csv"
```

### 3. Manual Question Evaluation

Evaluate a specific question against a specific context file, skipping the automatic question generation phase.

```bash
python -m code.main --question "What are the payment options?" --context "code/context/02_payments_billing.md"
```

This will:

1. Load `02_payments_billing.md`.
2. Save your question "What are the payment options?" to the database.
3. Generate 3 answers (Best, Vague, Incorrect) for this question using the Target Model.
4. Evaluate these answers using the Judge Model.
5. Save results to CSV/JSON and the database.

## Output Files

* **`evaluation_results.csv`** (or your custom name): Detailed row-by-row evaluation scores.
* **`statistics.json`**: Aggregated metrics (mean, median, std dev) and correlations.
* **`data/evaluation.db`**: SQLite database containing all persistent history.
