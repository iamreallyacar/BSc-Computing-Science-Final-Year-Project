import sys
from pathlib import Path
from typing import Any

import pytest

from llm_judge import cli
from llm_judge.datasets.mt_bench import (
    build_mt_bench_samples,
    load_samples,
    save_samples,
)


def _make_row(
    question_id: int,
    turn: int,
    model_a: str,
    model_b: str,
    winner: str,
    q1: str = "What is 2+2?",
    a1: str = "4",
    b1: str = "Four",
    q2: str = "Explain why.",
    a2: str = "Because 2 plus 2 equals 4.",
    b2: str = "Addition combines two pairs into four.",
) -> dict[str, Any]:
    conv_a = [{"role": "user", "content": q1}, {"role": "assistant", "content": a1}]
    conv_b = [{"role": "user", "content": q1}, {"role": "assistant", "content": b1}]
    if turn == 2:
        conv_a.extend([{"role": "user", "content": q2}, {"role": "assistant", "content": a2}])
        conv_b.extend([{"role": "user", "content": q2}, {"role": "assistant", "content": b2}])
    return {
        "question_id": question_id,
        "turn": turn,
        "model_a": model_a,
        "model_b": model_b,
        "winner": winner,
        "conversation_a": conv_a,
        "conversation_b": conv_b,
    }


def test_includes_turn1_and_turn2_with_prior_context() -> None:
    rows = [
        _make_row(1, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(1, turn=2, model_a="alpha", model_b="beta", winner="model_b"),
    ]

    samples = build_mt_bench_samples(rows, limit=None, seed=42)
    assert len(samples) == 2

    by_turn = {s.turn: s for s in samples}
    assert set(by_turn.keys()) == {1, 2}

    t1 = by_turn[1]
    assert t1.prior_prompt is None
    assert t1.prior_response_a is None
    assert t1.prior_response_b is None
    assert t1.prompt == "What is 2+2?"
    assert t1.response_a == "4"
    assert t1.response_b == "Four"
    assert t1.human_winner == "A"

    t2 = by_turn[2]
    assert t2.prior_prompt == "What is 2+2?"
    assert t2.prior_response_a == "4"
    assert t2.prior_response_b == "Four"
    assert t2.prompt == "Explain why."
    assert t2.response_a == "Because 2 plus 2 equals 4."
    assert t2.response_b == "Addition combines two pairs into four."
    assert t2.human_winner == "B"


def test_majority_vote_aggregation_and_exclusion() -> None:
    rows = [
        # Pair 1: 2 votes for A, 1 vote for B -> clear majority A
        _make_row(10, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(10, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(10, turn=1, model_a="alpha", model_b="beta", winner="model_b"),
        # Pair 2: 1 vote A, 1 vote B -> no clear majority -> excluded
        _make_row(11, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(11, turn=1, model_a="alpha", model_b="beta", winner="model_b"),
        # Pair 3: 1 vote A, 1 vote B, 1 vote tie -> no clear majority -> excluded
        _make_row(12, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(12, turn=1, model_a="alpha", model_b="beta", winner="model_b"),
        _make_row(12, turn=1, model_a="alpha", model_b="beta", winner="tie"),
        # Pair 4: 2 votes A, 1 vote B, 1 vote tie (50% is not >50%) -> excluded
        _make_row(13, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(13, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(13, turn=1, model_a="alpha", model_b="beta", winner="model_b"),
        _make_row(13, turn=1, model_a="alpha", model_b="beta", winner="tie"),
        # Pair 5: Reversed model order merges into same pair (2 votes for beta)
        _make_row(14, turn=1, model_a="alpha", model_b="beta", winner="model_b"),
        _make_row(14, turn=1, model_a="beta", model_b="alpha", winner="model_a"),
        # Pair 6: Tie (bothbad) maps to "tie"
        _make_row(15, turn=1, model_a="alpha", model_b="beta", winner="tie (bothbad)"),
    ]

    samples = build_mt_bench_samples(rows, limit=None, seed=42)
    by_qid = {s.question_id: s for s in samples}
    assert set(by_qid.keys()) == {10, 14, 15}
    assert by_qid[10].human_winner == "A"
    assert by_qid[14].model_a == "alpha"
    assert by_qid[14].model_b == "beta"
    assert by_qid[14].human_winner == "B"
    assert by_qid[15].human_winner == "tie"


def test_optional_limit_and_deterministic_seed(tmp_path: Path) -> None:
    rows = [
        _make_row(qid, turn=turn, model_a="alpha", model_b="beta", winner="model_a")
        for qid in range(1, 6)
        for turn in (1, 2)
    ]

    # No limit -> all 10 valid deduplicated pairs across both turns
    all_samples = build_mt_bench_samples(rows, limit=None, seed=7)
    assert len(all_samples) == 10

    # With limit & seed -> deterministic even when input row order is reversed
    run1 = build_mt_bench_samples(rows, limit=4, seed=123)
    run2 = build_mt_bench_samples(list(reversed(rows)), limit=4, seed=123)
    assert len(run1) == 4
    assert [s.model_dump() for s in run1] == [s.model_dump() for s in run2]

    # Round-trip save/load produces byte-for-byte identical files
    p1 = tmp_path / "run1.jsonl"
    p2 = tmp_path / "run2.jsonl"
    save_samples(run1, p1)
    save_samples(run2, p2)
    assert p1.read_bytes() == p2.read_bytes()
    assert load_samples(p1) == run1


def test_cli_prepare_reports_count_and_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    rows = [
        _make_row(1, turn=1, model_a="alpha", model_b="beta", winner="model_a"),
        _make_row(1, turn=2, model_a="alpha", model_b="beta", winner="tie"),
    ]
    out_file = tmp_path / "prepared.jsonl"

    monkeypatch.setattr(
        "llm_judge.datasets.mt_bench.load_dataset",
        lambda *_args, **_kwargs: rows,
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["llm-judge", "prepare", "--seed", "42", "--output", str(out_file)],
    )

    cli.main()
    captured = capsys.readouterr().out
    assert "2" in captured
    assert str(out_file) in captured
    assert out_file.exists()
    assert len(load_samples(out_file)) == 2
