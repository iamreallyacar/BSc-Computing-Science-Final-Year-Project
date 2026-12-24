import subprocess
import sys
from pathlib import Path

import pytest

from llm_judge.judge import invert_label
from llm_judge.metrics import compute_metrics
from llm_judge.report import InvalidJudgmentsError, generate_report
from llm_judge.schemas import EvalRecord, SinglePassResult


def _make_record(
    sample_id: str,
    human: str,
    fwd_raw: str,
    swap_raw: str,
    len_a: int = 100,
    len_b: int = 200,
    temperature: float = 0.0,
    seed: int | None = 42,
    timestamp: str = "2026-01-01T00:00:00+00:00",
) -> EvalRecord:
    swap_canonical = invert_label(swap_raw)  # type: ignore[arg-type]
    is_consistent = (
        fwd_raw != "invalid"
        and swap_canonical != "invalid"
        and fwd_raw == swap_canonical
    )
    return EvalRecord(
        sample_id=sample_id,
        dataset="mt_bench",
        model_name="test-judge",
        temperature=temperature,
        seed=seed,
        timestamp=timestamp,
        human_winner=human,  # type: ignore[arg-type]
        len_a=len_a,
        len_b=len_b,
        forward=SinglePassResult(
            order="AB",
            raw_winner=fwd_raw,  # type: ignore[arg-type]
            canonical_winner=fwd_raw,  # type: ignore[arg-type]
            reasoning="fwd",
            parse_error="bad json" if fwd_raw == "invalid" else None,
            latency_sec=1.0,
        ),
        swapped=SinglePassResult(
            order="BA",
            raw_winner=swap_raw,  # type: ignore[arg-type]
            canonical_winner=swap_canonical,
            reasoning="swap",
            parse_error="bad json" if swap_raw == "invalid" else None,
            latency_sec=1.0,
        ),
        is_consistent=is_consistent,
    )


def test_parse_failure_rate_and_report_config(tmp_path: Path) -> None:
    records = [
        # Consistent & agrees with human
        _make_record("s1", human="B", fwd_raw="B", swap_raw="A", len_a=50, len_b=200),
        # Forward invalid, swapped valid (1 parse failure)
        _make_record("s2", human="A", fwd_raw="invalid", swap_raw="B", len_a=50, len_b=200),
        # Both invalid (2 parse failures)
        _make_record("s3", human="tie", fwd_raw="invalid", swap_raw="invalid", len_a=100, len_b=100),
        # Inconsistent: always picks second slot ("B" in both passes)
        _make_record("s4", human="A", fwd_raw="B", swap_raw="B", len_a=200, len_b=50),
    ]

    summary = compute_metrics(records)
    assert summary["parse_failures"]["count"] == 3
    assert summary["parse_failures"]["total_judgments"] == 8
    assert summary["parse_failures"]["rate"] == 0.375
    assert summary["position_bias"]["always_second_slot"] == 1
    assert summary["position_bias"]["consistency_rate"] == 0.25
    assert summary["run_config"]["temperature"] == 0.0
    assert summary["run_config"]["seed"] == 42
    assert summary["run_config"]["timestamp"] == "2026-01-01T00:00:00+00:00"

    judgments_path = tmp_path / "judgments.jsonl"
    judgments_path.write_text(
        "\n".join(r.model_dump_json() for r in records) + "\n", encoding="utf-8"
    )
    _, _, md_path = generate_report(judgments_path)
    md = md_path.read_text(encoding="utf-8")
    assert "Parse Failures" in md
    assert "3/8 (37.5%)" in md
    assert "**Temperature**: 0.0" in md
    assert "**Seed**: 42" in md
    assert "2026-01-01T00:00:00+00:00" in md


def test_evaluate_cli_success(tmp_path: Path) -> None:
    records = [
        _make_record("s1", human="A", fwd_raw="A", swap_raw="B", len_a=150, len_b=50),
        _make_record("s2", human="B", fwd_raw="B", swap_raw="A", len_a=50, len_b=150),
    ]
    judgments_path = tmp_path / "judgments.jsonl"
    judgments_path.write_text(
        "\n".join(r.model_dump_json() for r in records) + "\n", encoding="utf-8"
    )

    proc = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "evaluate", "--run", str(judgments_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0
    assert "Judge Evaluation Report" in proc.stdout
    assert "Parse Failures" in proc.stdout
    assert str(tmp_path / "summary.md") in proc.stdout
    assert (tmp_path / "summary.md").exists()
    assert (tmp_path / "summary.json").exists()


@pytest.mark.parametrize(
    "setup_fn,expected_fragment",
    [
        (lambda p: p / "missing.jsonl", "not found"),
        (lambda p: _write(p / "empty.jsonl", ""), "empty"),
        (lambda p: _write(p / "bad_json.jsonl", "{not valid json\n"), "Corrupted"),
        (lambda p: _write(p / "bad_schema.jsonl", '{"sample_id": "s1"}\n'), "Corrupted"),
    ],
)
def test_evaluate_cli_errors(
    tmp_path: Path, setup_fn, expected_fragment: str
) -> None:
    target = setup_fn(tmp_path)

    with pytest.raises(InvalidJudgmentsError, match=expected_fragment):
        generate_report(target)

    proc = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "evaluate", "--run", str(target)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert expected_fragment in proc.stderr


def _write(path: Path, content: str) -> Path:
    path.write_text(content, encoding="utf-8")
    return path
