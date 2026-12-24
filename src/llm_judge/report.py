import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from llm_judge.metrics import LABELS, compute_metrics
from llm_judge.schemas import EvalRecord


class InvalidJudgmentsError(ValueError):
    """Raised when a judgments file is missing, empty, or corrupted."""


def load_records(path: Path) -> list[EvalRecord]:
    if not path.exists():
        raise InvalidJudgmentsError(
            f"Judgments file not found: {path}. Run 'llm-judge run' first or check the --run path."
        )
    if not path.is_file():
        raise InvalidJudgmentsError(
            f"Judgments path is not a file: {path}. Provide the path to a judgments.jsonl file."
        )

    records: list[EvalRecord] = []
    try:
        content = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise InvalidJudgmentsError(f"Could not read judgments file {path}: {exc}") from exc

    for lineno, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError as exc:
            raise InvalidJudgmentsError(
                f"Corrupted judgments file {path} at line {lineno}: invalid JSON ({exc.msg})."
            ) from exc
        try:
            records.append(EvalRecord.model_validate(data))
        except ValidationError as exc:
            first_err = exc.errors()[0]
            loc = ".".join(str(p) for p in first_err["loc"])
            raise InvalidJudgmentsError(
                f"Corrupted judgments file {path} at line {lineno}: invalid record at '{loc}' ({first_err['msg']})."
            ) from exc

    if not records:
        raise InvalidJudgmentsError(
            f"Judgments file is empty: {path}. Ensure the judge run completed at least one sample."
        )
    return records


def format_markdown_report(summary: dict[str, Any]) -> str:
    ag = summary["agreement"]
    pb = summary["position_bias"]
    lb = summary["length_bias"]
    pf = summary["parse_failures"]
    cfg = summary["run_config"]
    cm = summary["confusion_matrix_forward"]

    seed_display = str(cfg["seed"]) if cfg["seed"] is not None else "none"

    lines = [
        f"# Judge Evaluation Report: `{summary['model_name']}`",
        "",
        f"- **Dataset**: `{summary['dataset']}`",
        f"- **Samples evaluated**: {summary['num_samples']} (2 passes each: forward + swapped)",
        f"- **Temperature**: {cfg['temperature']}",
        f"- **Seed**: {seed_display}",
        f"- **Timestamp**: `{cfg['timestamp']}`",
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
        "## 4. Parse Failures",
        "",
        "| Metric | Value |",
        "| --- | ---: |",
        f"| Parse Failures | {pf['count']}/{pf['total_judgments']} ({pf['rate'] * 100:.1f}%) |",
        "",
        "## 5. Confusion Matrix (Human Rows vs. Forward Judge Columns)",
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
