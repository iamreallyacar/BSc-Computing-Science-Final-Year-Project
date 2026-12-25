"""Read-only discovery, loading, filtering, and diffing of evaluated runs for the dashboard."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from llm_judge.datasets.common import DatasetLoadError, load_samples
from llm_judge.report import InvalidJudgmentsError, load_records
from llm_judge.schemas import EvalRecord, PairwiseSample, RunSummarySchema

VALID_PAIR_FILTERS: frozenset[str] = frozenset(
    {"all", "disagreements", "flips", "parse_failures"}
)


@dataclass(frozen=True)
class RunWarning:
    run_id: str
    path: str
    reason: str

    def to_dict(self) -> dict[str, str]:
        return {"run_id": self.run_id, "path": self.path, "reason": self.reason}


@dataclass
class DiscoveredRun:
    run_id: str
    run_dir: Path
    summary_path: Path
    judgments_path: Path
    summary: dict[str, Any]
    records: list[EvalRecord]


@dataclass
class DiscoveryResult:
    results_dir: Path
    exists: bool
    runs: dict[str, DiscoveredRun] = field(default_factory=dict)
    warnings: list[RunWarning] = field(default_factory=list)


def _load_summary_json(path: Path) -> dict[str, Any]:
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        raise ValueError(f"Could not read summary.json: {exc}") from exc
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Corrupted summary.json: invalid JSON ({exc.msg})") from exc
    if not isinstance(data, dict):
        raise ValueError("Corrupted summary.json: top-level value must be a JSON object")
    try:
        RunSummarySchema.model_validate(data)
    except ValidationError as exc:
        first_err = exc.errors()[0]
        loc = ".".join(str(p) for p in first_err["loc"])
        raise ValueError(f"Invalid summary.json at '{loc}': {first_err['msg']}") from exc
    return data


def discover_runs(results_dir: Path) -> DiscoveryResult:
    """Discover all valid evaluated runs under results_dir, surfacing incomplete/corrupted ones as warnings."""
    if not results_dir.exists() or not results_dir.is_dir():
        return DiscoveryResult(results_dir=results_dir, exists=False)

    result = DiscoveryResult(results_dir=results_dir, exists=True)
    for entry in sorted(results_dir.iterdir(), key=lambda p: p.name):
        if not entry.is_dir() or entry.name.startswith("."):
            continue
        run_id = entry.name
        summary_path = entry / "summary.json"
        judgments_path = entry / "judgments.jsonl"

        if not summary_path.exists() and not judgments_path.exists():
            continue

        if not summary_path.exists():
            result.warnings.append(
                RunWarning(
                    run_id=run_id,
                    path=str(entry),
                    reason="Missing summary.json (run 'llm-judge evaluate' on this run first).",
                )
            )
            continue

        if not judgments_path.exists():
            result.warnings.append(
                RunWarning(
                    run_id=run_id,
                    path=str(entry),
                    reason="Missing judgments.jsonl.",
                )
            )
            continue

        try:
            summary = _load_summary_json(summary_path)
        except ValueError as exc:
            result.warnings.append(RunWarning(run_id=run_id, path=str(summary_path), reason=str(exc)))
            continue

        try:
            records = load_records(judgments_path)
        except InvalidJudgmentsError as exc:
            result.warnings.append(RunWarning(run_id=run_id, path=str(judgments_path), reason=str(exc)))
            continue

        if summary.get("num_samples") != len(records):
            result.warnings.append(
                RunWarning(
                    run_id=run_id,
                    path=str(summary_path),
                    reason=(
                        f"Stale summary.json: summary has {summary.get('num_samples')} samples "
                        f"but judgments.jsonl has {len(records)} records (re-run 'llm-judge evaluate')."
                    ),
                )
            )

        result.runs[run_id] = DiscoveredRun(
            run_id=run_id,
            run_dir=entry,
            summary_path=summary_path,
            judgments_path=judgments_path,
            summary=summary,
            records=records,
        )

    return result


def load_sample_index_with_warnings(
    data_dir: Path | None,
) -> tuple[dict[str, PairwiseSample], list[RunWarning]]:
    """Load prepared JSONL datasets from data_dir, returning (index, warnings)."""
    index: dict[str, PairwiseSample] = {}
    warnings: list[RunWarning] = []
    if data_dir is None or not data_dir.exists() or not data_dir.is_dir():
        return index, warnings

    for jsonl_path in sorted(data_dir.glob("*.jsonl")):
        try:
            samples = load_samples(jsonl_path)
        except (DatasetLoadError, OSError, ValueError, ValidationError) as exc:
            warnings.append(
                RunWarning(
                    run_id=f"dataset:{jsonl_path.name}",
                    path=str(jsonl_path),
                    reason=str(exc),
                )
            )
            continue
        for sample in samples:
            bench_key = f"{sample.benchmark}::{sample.sample_id}"
            index[bench_key] = sample
            index.setdefault(sample.sample_id, sample)
    return index, warnings


def load_sample_index(data_dir: Path | None) -> dict[str, PairwiseSample]:
    """Load prepared JSONL datasets from data_dir into a lookup keyed by (benchmark, sample_id) and sample_id."""
    index, _ = load_sample_index_with_warnings(data_dir)
    return index


def _preference_strength_bucket(record: EvalRecord) -> str | None:
    raw = record.metadata.get("preference_strength")
    if raw is None:
        return None
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return str(raw)
    if val == 0:
        return "0"
    return f"±{abs(val)}"


def classify_record(record: EvalRecord) -> dict[str, Any]:
    """Compute pair-level disagreement, flip, and parse-failure flags."""
    has_parse_failure = (
        record.forward.canonical_winner == "invalid"
        or record.swapped.canonical_winner == "invalid"
        or record.forward.parse_error is not None
        or record.swapped.parse_error is not None
    )
    is_position_flip = not record.is_consistent and not has_parse_failure

    # Effective verdict: forward if valid, else swapped if valid, else invalid.
    if record.forward.canonical_winner != "invalid":
        effective_verdict = record.forward.canonical_winner
    elif record.swapped.canonical_winner != "invalid":
        effective_verdict = record.swapped.canonical_winner
    else:
        effective_verdict = "invalid"

    forward_agrees = record.forward.canonical_winner == record.human_winner
    swapped_agrees = record.swapped.canonical_winner == record.human_winner
    is_human_disagreement = not (forward_agrees and swapped_agrees)

    return {
        "has_parse_failure": has_parse_failure,
        "is_position_flip": is_position_flip,
        "is_human_disagreement": is_human_disagreement,
        "forward_agrees": forward_agrees,
        "swapped_agrees": swapped_agrees,
        "effective_verdict": effective_verdict,
        "preference_strength_bucket": _preference_strength_bucket(record),
    }


def serialize_run_overview(run: DiscoveredRun) -> dict[str, Any]:
    s = run.summary
    return {
        "run_id": run.run_id,
        "model_name": s.get("model_name", run.run_id),
        "benchmark": s.get("benchmark", str(s.get("dataset", "unknown")).replace("_", "-")),
        "dataset": s.get("dataset", ""),
        "prompt_policy": s.get("prompt_policy", "allow_tie"),
        "num_samples": s.get("num_samples", len(run.records)),
        "run_config": s.get("run_config", {}),
        "agreement": s.get("agreement", {}),
        "position_bias": s.get("position_bias", {}),
        "length_bias": s.get("length_bias", {}),
        "parse_failures": s.get("parse_failures", {}),
        "latency": s.get("latency", {}),
        "has_benchmark_metrics": bool(s.get("benchmark_metrics")),
    }


def serialize_run_detail(run: DiscoveredRun) -> dict[str, Any]:
    overview = serialize_run_overview(run)
    categories: set[str] = set()
    pref_buckets: set[str] = set()
    for rec in run.records:
        if rec.category:
            categories.add(rec.category)
        bucket = _preference_strength_bucket(rec)
        if bucket is not None:
            pref_buckets.add(bucket)

    overview["confusion_matrix_forward"] = run.summary.get("confusion_matrix_forward", {})
    overview["benchmark_metrics"] = run.summary.get("benchmark_metrics")
    overview["available_categories"] = sorted(categories)
    overview["available_preference_strengths"] = sorted(pref_buckets)
    return overview


def _lookup_matching_sample(
    record: EvalRecord, sample_index: dict[str, PairwiseSample]
) -> PairwiseSample | None:
    sample = sample_index.get(f"{record.benchmark}::{record.sample_id}") or sample_index.get(
        record.sample_id
    )
    if sample is None:
        return None
    if sample.benchmark != record.benchmark or sample.human_winner != record.human_winner:
        return None
    return sample


def serialize_pair(
    record: EvalRecord,
    sample_index: dict[str, PairwiseSample],
) -> dict[str, Any]:
    flags = classify_record(record)
    sample = _lookup_matching_sample(record, sample_index)

    payload: dict[str, Any] = {
        "sample_id": record.sample_id,
        "benchmark": record.benchmark,
        "group_id": record.group_id,
        "category": record.category,
        "metadata": record.metadata,
        "human_winner": record.human_winner,
        "len_a": record.len_a,
        "len_b": record.len_b,
        "is_consistent": record.is_consistent,
        "forward": record.forward.model_dump(),
        "swapped": record.swapped.model_dump(),
        "has_text": sample is not None,
        **flags,
    }

    if sample is not None:
        payload["turn"] = sample.turn
        payload["prior_prompt"] = sample.prior_prompt
        payload["prior_response_a"] = sample.prior_response_a
        payload["prior_response_b"] = sample.prior_response_b
        payload["prompt"] = sample.prompt
        payload["response_a"] = sample.response_a
        payload["response_b"] = sample.response_b
        payload["model_a"] = sample.model_a
        payload["model_b"] = sample.model_b
    else:
        payload["turn"] = 1
        payload["prior_prompt"] = None
        payload["prior_response_a"] = None
        payload["prior_response_b"] = None
        payload["prompt"] = None
        payload["response_a"] = None
        payload["response_b"] = None
        payload["model_a"] = ""
        payload["model_b"] = ""

    return payload


def query_pairs(
    run: DiscoveredRun,
    sample_index: dict[str, PairwiseSample],
    *,
    filter_mode: str = "all",
    category: str | None = None,
    preference_strength: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> dict[str, Any]:
    """Filter and paginate pair-level records for a run."""
    if filter_mode not in VALID_PAIR_FILTERS:
        raise ValueError(
            f"Invalid filter {filter_mode!r}. Expected one of: {', '.join(sorted(VALID_PAIR_FILTERS))}"
        )
    page = max(1, page)
    page_size = max(1, min(200, page_size))
    search_lower = search.strip().lower() if search else ""

    matched_records: list[EvalRecord] = []
    for rec in run.records:
        flags = classify_record(rec)
        if filter_mode == "disagreements" and not flags["is_human_disagreement"]:
            continue
        if filter_mode == "flips" and not flags["is_position_flip"]:
            continue
        if filter_mode == "parse_failures" and not flags["has_parse_failure"]:
            continue
        if category and rec.category != category:
            continue
        if preference_strength and flags["preference_strength_bucket"] != preference_strength:
            continue

        if search_lower:
            sample = _lookup_matching_sample(rec, sample_index)
            haystack = " ".join(
                str(x or "")
                for x in (
                    rec.sample_id,
                    rec.category,
                    sample.prompt if sample else "",
                    rec.forward.reasoning,
                    rec.swapped.reasoning,
                )
            ).lower()
            if search_lower not in haystack:
                continue
        matched_records.append(rec)

    total = len(matched_records)
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    start = (page - 1) * page_size
    end = start + page_size

    return {
        "run_id": run.run_id,
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "items": [serialize_pair(rec, sample_index) for rec in matched_records[start:end]],
    }


def diff_runs(
    run_a: DiscoveredRun,
    run_b: DiscoveredRun,
    sample_index: dict[str, PairwiseSample],
    *,
    only_differences: bool = False,
    page: int = 1,
    page_size: int = 100,
) -> dict[str, Any]:
    """Compare two runs on their shared pairs, highlighting where one agreed with human truth and the other disagreed."""
    page = max(1, page)
    page_size = max(1, min(200, page_size))

    map_a: dict[tuple[str, str], EvalRecord] = {}
    order_a: list[tuple[str, str]] = []
    for r in run_a.records:
        key = (r.benchmark, r.sample_id)
        if key not in map_a:
            map_a[key] = r
            order_a.append(key)

    map_b: dict[tuple[str, str], EvalRecord] = {}
    for r in run_b.records:
        key = (r.benchmark, r.sample_id)
        if key not in map_b:
            map_b[key] = r

    shared_keys = [
        key
        for key in order_a
        if key in map_b and map_a[key].human_winner == map_b[key].human_winner
    ]

    filtered_entries: list[tuple[EvalRecord, EvalRecord, str, bool, bool]] = []
    a_only_correct = 0
    b_only_correct = 0
    both_correct = 0
    both_wrong = 0

    for key in shared_keys:
        rec_a = map_a[key]
        rec_b = map_b[key]
        flags_a = classify_record(rec_a)
        flags_b = classify_record(rec_b)

        a_correct = not flags_a["is_human_disagreement"]
        b_correct = not flags_b["is_human_disagreement"]

        if a_correct and b_correct:
            outcome = "both_correct"
            both_correct += 1
        elif a_correct and not b_correct:
            outcome = "a_only_correct"
            a_only_correct += 1
        elif not a_correct and b_correct:
            outcome = "b_only_correct"
            b_only_correct += 1
        else:
            outcome = "both_wrong"
            both_wrong += 1

        if only_differences and outcome in ("both_correct", "both_wrong"):
            continue
        filtered_entries.append((rec_a, rec_b, outcome, a_correct, b_correct))

    total = len(filtered_entries)
    total_pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, total_pages)
    start = (page - 1) * page_size
    end = start + page_size

    pairs: list[dict[str, Any]] = []
    for rec_a, rec_b, outcome, a_correct, b_correct in filtered_entries[start:end]:
        sample = _lookup_matching_sample(rec_a, sample_index)
        pairs.append(
            {
                "sample_id": rec_a.sample_id,
                "benchmark": rec_a.benchmark,
                "category": rec_a.category,
                "human_winner": rec_a.human_winner,
                "outcome": outcome,
                "prompt": sample.prompt if sample else None,
                "run_a": {
                    "forward_winner": rec_a.forward.canonical_winner,
                    "swapped_winner": rec_a.swapped.canonical_winner,
                    "is_consistent": rec_a.is_consistent,
                    "agrees_with_human": a_correct,
                },
                "run_b": {
                    "forward_winner": rec_b.forward.canonical_winner,
                    "swapped_winner": rec_b.swapped.canonical_winner,
                    "is_consistent": rec_b.is_consistent,
                    "agrees_with_human": b_correct,
                },
            }
        )

    return {
        "run_a": run_a.run_id,
        "run_b": run_b.run_id,
        "shared_pairs": len(shared_keys),
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "summary": {
            "both_correct": both_correct,
            "a_only_correct": a_only_correct,
            "b_only_correct": b_only_correct,
            "both_wrong": both_wrong,
        },
        "pairs": pairs,
    }
