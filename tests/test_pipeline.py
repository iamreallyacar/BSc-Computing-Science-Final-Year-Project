from pathlib import Path

from llm_judge.judge import invert_label
from llm_judge.metrics import cohens_kappa, compute_metrics
from llm_judge.report import generate_report
from llm_judge.schemas import EvalRecord, SinglePassResult


def _make_record(
    sample_id: str,
    human: str,
    fwd_raw: str,
    swap_raw: str,
    len_a: int = 100,
    len_b: int = 200,
) -> EvalRecord:
    swap_canonical = invert_label(swap_raw)  # type: ignore[arg-type]
    return EvalRecord(
        sample_id=sample_id,
        dataset="mt_bench",
        model_name="test-judge",
        human_winner=human,  # type: ignore[arg-type]
        len_a=len_a,
        len_b=len_b,
        forward=SinglePassResult(
            raw_winner=fwd_raw,  # type: ignore[arg-type]
            canonical_winner=fwd_raw,  # type: ignore[arg-type]
            reasoning="fwd",
            latency_sec=1.0,
        ),
        swapped=SinglePassResult(
            raw_winner=swap_raw,  # type: ignore[arg-type]
            canonical_winner=swap_canonical,
            reasoning="swap",
            latency_sec=1.0,
        ),
        is_consistent=(fwd_raw == swap_canonical),
    )


def test_cohens_kappa_perfect() -> None:
    assert cohens_kappa(["A", "B", "tie"], ["A", "B", "tie"]) == 1.0


def test_metrics_and_report(tmp_path: Path) -> None:
    records = [
        # Consistent & agrees with human (picks B, which is longer)
        _make_record("s1", human="B", fwd_raw="B", swap_raw="A", len_a=50, len_b=200),
        # Consistent & agrees with human (picks A, which is shorter)
        _make_record("s2", human="A", fwd_raw="A", swap_raw="B", len_a=50, len_b=200),
        # Inconsistent: always picks first slot ("A" in both passes)
        _make_record("s3", human="B", fwd_raw="A", swap_raw="A", len_a=50, len_b=200),
        # Consistent tie
        _make_record("s4", human="tie", fwd_raw="tie", swap_raw="tie", len_a=100, len_b=100),
    ]

    summary = compute_metrics(records)
    assert summary["num_samples"] == 4
    assert summary["agreement"]["forward_accuracy"] == 0.75
    assert summary["position_bias"]["consistency_rate"] == 0.75
    assert summary["position_bias"]["always_first_slot"] == 1
    assert summary["agreement"]["consistent_only_accuracy"] == 1.0

    judgments_path = tmp_path / "judgments.jsonl"
    judgments_path.write_text(
        "\n".join(r.model_dump_json() for r in records) + "\n", encoding="utf-8"
    )
    _, json_path, md_path = generate_report(judgments_path)
    assert json_path.exists()
    assert md_path.exists()
    assert "Position Consistency" in md_path.read_text(encoding="utf-8")
