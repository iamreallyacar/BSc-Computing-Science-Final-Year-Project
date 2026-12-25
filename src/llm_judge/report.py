import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from llm_judge.datasets.common import atomic_write_text
from llm_judge.metrics import LABELS, compute_metrics
from llm_judge.schemas import EvalRecord, RunSummarySchema

RB1_DISPLAY_NAMES: dict[str, str] = {
    "chat": "Chat",
    "chat-hard": "Chat Hard",
    "safety": "Safety",
    "reasoning": "Reasoning",
}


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
        with path.open("r", encoding="utf-8") as f:
            for lineno, raw_line in enumerate(f, start=1):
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
    except (OSError, UnicodeError) as exc:
        raise InvalidJudgmentsError(f"Could not read judgments file {path}: {exc}") from exc

    if not records:
        raise InvalidJudgmentsError(
            f"Judgments file is empty: {path}. Ensure the judge run completed at least one sample."
        )
    return records


def _format_benchmark_section(bench_metrics: dict[str, Any]) -> list[str]:
    btype = bench_metrics.get("type")
    lines: list[str] = []

    if btype == "rewardbench-v1":
        lines.extend(
            [
                "",
                "## 6. RewardBench v1 Category Breakdown",
                "",
                "| Category | Pairs | Forward Accuracy | Swapped Accuracy | Consistency |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for cat, stats in bench_metrics["per_category"].items():
            display = RB1_DISPLAY_NAMES.get(cat, cat)
            lines.append(
                f"| {display} | {stats['count']} | {stats['forward_accuracy'] * 100:.1f}% | "
                f"{stats['swapped_accuracy'] * 100:.1f}% | {stats['consistency_rate'] * 100:.1f}% |"
            )
        lines.extend(
            [
                "",
                f"- **Category-Averaged Overall Score**: {bench_metrics['category_averaged_score'] * 100:.1f}%",
            ]
        )

    elif btype == "rewardbench-v2":
        lines.extend(
            [
                "",
                "## 6. RewardBench v2 Category & Prompt-Level Breakdown",
                "",
                "| Category | Pairs | Prompts | Pairwise Accuracy | Prompt-Level Accuracy |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for cat, stats in bench_metrics["per_category"].items():
            lines.append(
                f"| {cat} | {stats['count']} | {stats['num_prompts']} | "
                f"{stats['pairwise_accuracy'] * 100:.1f}% | {stats['prompt_accuracy'] * 100:.1f}% |"
            )
        lines.extend(
            [
                "",
                f"- **Overall Prompt-Level Accuracy**: {bench_metrics['overall_prompt_accuracy'] * 100:.1f}% ({bench_metrics['total_prompts']} prompts)",
                f"- **Category-Averaged Overall Score**: {bench_metrics['category_averaged_score'] * 100:.1f}%",
            ]
        )

    elif btype == "helpsteer2":
        lines.extend(
            [
                "",
                "## 6. HelpSteer2 Breakdown by Preference Strength",
                "",
                "| Preference Strength | Pairs | Forward Accuracy | Swapped Accuracy | Consistency |",
                "| --- | ---: | ---: | ---: | ---: |",
            ]
        )
        for strength_label, stats in bench_metrics["by_preference_strength"].items():
            lines.append(
                f"| {strength_label} | {stats['count']} | {stats['forward_accuracy'] * 100:.1f}% | "
                f"{stats['swapped_accuracy'] * 100:.1f}% | {stats['consistency_rate'] * 100:.1f}% |"
            )

    return lines


def format_markdown_report(summary: dict[str, Any]) -> str:
    ag = summary["agreement"]
    pb = summary["position_bias"]
    lb = summary["length_bias"]
    pf = summary["parse_failures"]
    cfg = summary["run_config"]
    cm = summary["confusion_matrix_forward"]

    seed_display = str(cfg["seed"]) if cfg["seed"] is not None else "none"
    benchmark_display = summary.get("benchmark", summary["dataset"])
    policy_display = summary.get("prompt_policy", "allow_tie")

    lines = [
        f"# Judge Evaluation Report: `{summary['model_name']}`",
        "",
        f"- **Dataset**: `{summary['dataset']}`",
        f"- **Benchmark**: `{benchmark_display}`",
        f"- **Prompt policy**: `{policy_display}`",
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

    bench_metrics = summary.get("benchmark_metrics")
    if bench_metrics:
        lines.extend(_format_benchmark_section(bench_metrics))

    return "\n".join(lines) + "\n"


def generate_report(judgments_path: Path) -> tuple[dict[str, Any], Path, Path]:
    records = load_records(judgments_path)
    try:
        summary = compute_metrics(records)
    except ValueError as exc:
        raise InvalidJudgmentsError(f"Invalid judgments file {judgments_path}: {exc}") from exc

    json_path = judgments_path.parent / "summary.json"
    md_path = judgments_path.parent / "summary.md"

    atomic_write_text(json_path, json.dumps(summary, indent=2) + "\n")
    atomic_write_text(md_path, format_markdown_report(summary))
    return summary, json_path, md_path


def _load_run_summary(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise InvalidJudgmentsError(f"Run file not found: {path}")
    if path.suffix == ".json":
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise InvalidJudgmentsError(f"Invalid summary JSON {path}: {exc}") from exc
        if not isinstance(data, dict):
            raise InvalidJudgmentsError(f"File is not a valid summary.json: {path}")
        try:
            RunSummarySchema.model_validate(data)
        except ValidationError as exc:
            first_err = exc.errors()[0]
            loc = ".".join(str(p) for p in first_err["loc"])
            raise InvalidJudgmentsError(
                f"Invalid summary.json {path} at '{loc}': {first_err['msg']}"
            ) from exc
        return data
    records = load_records(path)
    try:
        return compute_metrics(records)
    except ValueError as exc:
        raise InvalidJudgmentsError(f"Invalid judgments file {path}: {exc}") from exc


def format_cross_benchmark_summary(summaries: list[dict[str, Any]]) -> str:
    lines = [
        "# Cross-Benchmark Evaluation Summary",
        "",
        "| Model | Benchmark | Policy | Samples | Fwd Acc | Swap Acc | Cohen's κ | Consistency | Parse Fail | Benchmark Score |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for s in summaries:
        ag = s["agreement"]
        pb = s["position_bias"]
        pf = s["parse_failures"]
        bm = s.get("benchmark_metrics", {})
        if "category_averaged_score" in bm:
            bench_score = f"{bm['category_averaged_score'] * 100:.1f}%"
        else:
            bench_score = "—"
        lines.append(
            f"| `{s['model_name']}` | `{s.get('benchmark', s['dataset'])}` | "
            f"`{s.get('prompt_policy', 'allow_tie')}` | {s['num_samples']} | "
            f"{ag['forward_accuracy'] * 100:.1f}% | {ag['swapped_accuracy'] * 100:.1f}% | "
            f"{ag['forward_cohens_kappa']:.3f} | {pb['consistency_rate'] * 100:.1f}% | "
            f"{pf['rate'] * 100:.1f}% | {bench_score} |"
        )
    return "\n".join(lines) + "\n"


def summarize_runs(
    run_paths: list[Path],
    output_path: Path | None = None,
) -> tuple[list[dict[str, Any]], str]:
    if not run_paths:
        raise InvalidJudgmentsError("At least one run path is required for summarize.")
    summaries = [_load_run_summary(p) for p in run_paths]
    markdown = format_cross_benchmark_summary(summaries)
    if output_path is not None:
        atomic_write_text(output_path, markdown)
    return summaries, markdown
