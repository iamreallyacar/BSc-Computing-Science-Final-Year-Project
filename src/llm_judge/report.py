import json
from pathlib import Path
from typing import Any

from llm_judge.metrics import LABELS, compute_metrics
from llm_judge.schemas import EvalRecord


def load_records(path: Path) -> list[EvalRecord]:
    records: list[EvalRecord] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(EvalRecord.model_validate(json.loads(line)))
    return records


def format_markdown_report(summary: dict[str, Any]) -> str:
    ag = summary["agreement"]
    pb = summary["position_bias"]
    lb = summary["length_bias"]
    cm = summary["confusion_matrix_forward"]

    lines = [
        f"# Judge Evaluation Report: `{summary['model_name']}`",
        "",
        f"- **Dataset**: `{summary['dataset']}`",
        f"- **Samples evaluated**: {summary['num_samples']} (2 passes each: forward + swapped)",
        f"- **Mean latency**: {summary['latency']['mean_sec_per_call']:.2f}s / call",
        "",
        "## 1. Human–Judge Agreement",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Forward Agreement | {ag['forward_accuracy'] * 100:.1f}% |",
        f"| Forward Cohen's κ | {ag['forward_cohens_kappa']:.3f} |",
        f"| Swapped Agreement | {ag['swapped_accuracy'] * 100:.1f}% |",
        f"| Swapped Cohen's κ | {ag['swapped_cohens_kappa']:.3f} |",
        f"| Consistent-Only Agreement | {ag['consistent_only_accuracy'] * 100:.1f}% |",
        "",
        "## 2. Position Consistency & Bias",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Position Consistency | {pb['consistency_rate'] * 100:.1f}% ({pb['num_consistent']}/{summary['num_samples']}) |",
        f"| Always Picked Slot 1 (A) | {pb['always_first_slot']} |",
        f"| Always Picked Slot 2 (B) | {pb['always_second_slot']} |",
        f"| Other Flips (e.g. tie ↔ win) | {pb['other_inconsistent']} |",
        "",
        "## 3. Length Bias (Non-Tie Pairs)",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Humans picked longer response | {lb['human_picks_longer_rate'] * 100:.1f}% |",
        f"| Judge picked longer response | {lb['judge_picks_longer_rate'] * 100:.1f}% |",
        f"| Delta (Judge − Human) | {lb['length_bias_delta'] * 100:+.1f}% |",
        "",
        "## 4. Confusion Matrix (Human Rows vs. Forward Judge Columns)",
        "",
        "| Human \\ Judge | A | B | tie |",
        "| --- | ---: | ---: | ---: |",
    ]
    for label in LABELS:
        row = cm[label]
        lines.append(f"| **{label}** | {row['A']} | {row['B']} | {row['tie']} |")

    return "\n".join(lines) + "\n"


def generate_report(judgments_path: Path) -> tuple[dict[str, Any], Path, Path]:
    records = load_records(judgments_path)
    summary = compute_metrics(records)

    json_path = judgments_path.parent / "summary.json"
    md_path = judgments_path.parent / "summary.md"

    json_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    md_path.write_text(format_markdown_report(summary), encoding="utf-8")
    return summary, json_path, md_path
