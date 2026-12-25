import concurrent.futures
import json
import random
import threading
from pathlib import Path

import httpx
import pytest

from llm_judge.dashboard_server import create_dashboard_server
from llm_judge.report import generate_report
from llm_judge.schemas import EvalRecord, PairwiseSample, SinglePassResult


def _make_record(
    sample_id: str,
    *,
    benchmark: str = "mt-bench",
    model_name: str = "model-a",
    human_winner: str = "A",
    fwd_winner: str = "A",
    swap_canonical: str = "A",
    category: str | None = None,
    group_id: str | None = None,
    metadata: dict | None = None,
    parse_error: str | None = None,
) -> EvalRecord:
    swap_raw = (
        "invalid"
        if swap_canonical == "invalid"
        else ("tie" if swap_canonical == "tie" else ("B" if swap_canonical == "A" else "A"))
    )
    is_consistent = (
        fwd_winner != "invalid"
        and swap_canonical != "invalid"
        and fwd_winner == swap_canonical
    )
    return EvalRecord(
        sample_id=sample_id,
        dataset=benchmark.replace("-", "_"),
        benchmark=benchmark,
        prompt_policy="forced_choice" if benchmark.startswith("rewardbench") else "allow_tie",
        group_id=group_id,
        category=category,
        metadata=metadata or {},
        model_name=model_name,
        temperature=0.0,
        seed=42,
        human_winner=human_winner,
        len_a=120,
        len_b=90,
        forward=SinglePassResult(
            order="AB",
            raw_output=f'{{"winner": "{fwd_winner}", "reasoning": "fwd {sample_id}"}}',
            raw_winner=fwd_winner,
            canonical_winner=fwd_winner,
            reasoning=f"fwd {sample_id}",
            parse_error=parse_error,
            latency_sec=0.5,
        ),
        swapped=SinglePassResult(
            order="BA",
            raw_output=f'{{"winner": "{swap_raw}", "reasoning": "swap {sample_id}"}}',
            raw_winner=swap_raw,
            canonical_winner=swap_canonical,
            reasoning=f"swap {sample_id}",
            parse_error=None,
            latency_sec=0.5,
        ),
        is_consistent=is_consistent,
    )


def _write_evaluated_run(results_dir: Path, run_name: str, records: list[EvalRecord]) -> Path:
    run_dir = results_dir / run_name
    run_dir.mkdir(parents=True, exist_ok=True)
    judgments_path = run_dir / "judgments.jsonl"
    judgments_path.write_text(
        "\n".join(r.model_dump_json() for r in records) + "\n",
        encoding="utf-8",
    )
    generate_report(judgments_path)
    return run_dir


def _write_samples(data_dir: Path, filename: str, samples: list[PairwiseSample]) -> None:
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / filename).write_text(
        "\n".join(s.model_dump_json() for s in samples) + "\n",
        encoding="utf-8",
    )


def _start_server(results_dir: Path, data_dir: Path | None = None):
    server = create_dashboard_server(results_dir, host="127.0.0.1", port=0, data_dir=data_dir)
    host, port = server.server_address[:2]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, f"http://{host}:{port}"


def test_dashboard_missing_and_empty_results_dir(tmp_path: Path) -> None:
    missing_dir = tmp_path / "does_not_exist"
    server, base_url = _start_server(missing_dir)
    try:
        res = httpx.get(f"{base_url}/api/runs")
        assert res.status_code == 200
        body = res.json()
        assert body["exists"] is False
        assert body["runs"] == []
        assert body["warnings"] == []

        html = httpx.get(f"{base_url}/")
        assert html.status_code == 200
        assert "LLM-as-a-Judge Dashboard" in html.text
    finally:
        server.shutdown()
        server.server_close()

    empty_dir = tmp_path / "empty_results"
    empty_dir.mkdir()
    server, base_url = _start_server(empty_dir)
    try:
        res = httpx.get(f"{base_url}/api/runs")
        assert res.status_code == 200
        body = res.json()
        assert body["exists"] is True
        assert body["runs"] == []
        assert body["warnings"] == []
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_discovery_and_malformed_run_resilience(tmp_path: Path) -> None:
    results_dir = tmp_path / "results"
    _write_evaluated_run(
        results_dir,
        "good-run",
        [_make_record("p1", model_name="gemma-4")],
    )

    # Incomplete run: judgments.jsonl without summary.json
    incomplete = results_dir / "incomplete-run"
    incomplete.mkdir(parents=True)
    (incomplete / "judgments.jsonl").write_text(
        _make_record("p1").model_dump_json() + "\n", encoding="utf-8"
    )

    # Corrupted summary.json
    corrupt_summary = results_dir / "corrupt-summary"
    corrupt_summary.mkdir(parents=True)
    (corrupt_summary / "summary.json").write_text("{not valid json", encoding="utf-8")
    (corrupt_summary / "judgments.jsonl").write_text(
        _make_record("p1").model_dump_json() + "\n", encoding="utf-8"
    )

    # Corrupted judgments.jsonl
    corrupt_judgments = results_dir / "corrupt-judgments"
    corrupt_judgments.mkdir(parents=True)
    (corrupt_judgments / "summary.json").write_text(
        (results_dir / "good-run" / "summary.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (corrupt_judgments / "judgments.jsonl").write_text("bad jsonl\n", encoding="utf-8")

    server, base_url = _start_server(results_dir)
    try:
        res = httpx.get(f"{base_url}/api/runs")
        assert res.status_code == 200
        data = res.json()
        assert [r["run_id"] for r in data["runs"]] == ["good-run"]
        warning_ids = {w["run_id"] for w in data["warnings"]}
        assert warning_ids == {"incomplete-run", "corrupt-summary", "corrupt-judgments"}
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_read_only_and_loopback_enforcement(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="loopback"):
        create_dashboard_server(tmp_path, host="0.0.0.0", port=0)

    server, base_url = _start_server(tmp_path)
    try:
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            res = httpx.request(method, f"{base_url}/api/runs")
            assert res.status_code == 405
        assert httpx.get(f"{base_url}/static/app.js").status_code == 200
        assert httpx.get(f"{base_url}/static/styles.css").status_code == 200
        assert httpx.get(f"{base_url}/static/%2e%2e/cli.py").status_code == 400
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_filtering_pagination_and_text_lookup(tmp_path: Path) -> None:
    results_dir = tmp_path / "results"
    data_dir = tmp_path / "data"

    records = [
        # Agree & consistent
        _make_record(
            "hs-1",
            benchmark="helpsteer2",
            model_name="m1",
            human_winner="A",
            fwd_winner="A",
            swap_canonical="A",
            category="general",
            metadata={"preference_strength": -3},
        ),
        # Human disagreement (consistent wrong)
        _make_record(
            "hs-2",
            benchmark="helpsteer2",
            model_name="m1",
            human_winner="A",
            fwd_winner="B",
            swap_canonical="B",
            category="coding",
            metadata={"preference_strength": -2},
        ),
        # Position flip
        _make_record(
            "hs-3",
            benchmark="helpsteer2",
            model_name="m1",
            human_winner="B",
            fwd_winner="A",
            swap_canonical="B",
            category="coding",
            metadata={"preference_strength": 1},
        ),
        # Parse failure
        _make_record(
            "hs-4",
            benchmark="helpsteer2",
            model_name="m1",
            human_winner="tie",
            fwd_winner="invalid",
            swap_canonical="tie",
            category="general",
            metadata={"preference_strength": 0},
            parse_error="Malformed JSON",
        ),
    ]
    _write_evaluated_run(results_dir, "hs2-run", records)
    _write_samples(
        data_dir,
        "helpsteer2_sample.jsonl",
        [
            PairwiseSample(
                sample_id="hs-1",
                benchmark="helpsteer2",
                turn=2,
                prior_prompt="Prior Q",
                prior_response_a="Prior A",
                prior_response_b="Prior B",
                prompt="Followup Q",
                response_a="Resp A",
                response_b="Resp B",
                human_winner="A",
            )
        ],
    )

    server, base_url = _start_server(results_dir, data_dir=data_dir)
    try:
        detail = httpx.get(f"{base_url}/api/runs/hs2-run").json()
        assert detail["benchmark_metrics"]["type"] == "helpsteer2"
        assert set(detail["available_categories"]) == {"coding", "general"}
        assert set(detail["available_preference_strengths"]) == {"0", "±1", "±2", "±3"}

        # Pagination
        p1 = httpx.get(f"{base_url}/api/runs/hs2-run/pairs?page=1&page_size=2").json()
        assert p1["total"] == 4
        assert p1["total_pages"] == 2
        assert len(p1["items"]) == 2
        assert p1["items"][0]["has_text"] is True
        assert p1["items"][0]["prior_prompt"] == "Prior Q"
        assert p1["items"][1]["has_text"] is False

        # Filter: flips
        flips = httpx.get(f"{base_url}/api/runs/hs2-run/pairs?filter=flips").json()
        assert [i["sample_id"] for i in flips["items"]] == ["hs-3"]

        # Filter: parse_failures
        pf = httpx.get(f"{base_url}/api/runs/hs2-run/pairs?filter=parse_failures").json()
        assert [i["sample_id"] for i in pf["items"]] == ["hs-4"]

        # Filter: disagreements (hs-2 wrong, hs-3 flipped, hs-4 parse fail)
        dis = httpx.get(f"{base_url}/api/runs/hs2-run/pairs?filter=disagreements").json()
        assert {i["sample_id"] for i in dis["items"]} == {"hs-2", "hs-3", "hs-4"}

        # Filter: category + preference_strength
        cat = httpx.get(
            f"{base_url}/api/runs/hs2-run/pairs?category=coding&preference_strength=%C2%B12"
        ).json()
        assert [i["sample_id"] for i in cat["items"]] == ["hs-2"]
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_run_vs_run_diff(tmp_path: Path) -> None:
    results_dir = tmp_path / "results"
    _write_evaluated_run(
        results_dir,
        "run-a",
        [
            _make_record("p1", model_name="a", human_winner="A", fwd_winner="A", swap_canonical="A"),
            _make_record("p2", model_name="a", human_winner="B", fwd_winner="A", swap_canonical="A"),
            _make_record("p3", model_name="a", human_winner="A", fwd_winner="A", swap_canonical="A"),
        ],
    )
    _write_evaluated_run(
        results_dir,
        "run-b",
        [
            _make_record("p1", model_name="b", human_winner="A", fwd_winner="A", swap_canonical="A"),
            _make_record("p2", model_name="b", human_winner="B", fwd_winner="B", swap_canonical="B"),
            _make_record("p3", model_name="b", human_winner="A", fwd_winner="B", swap_canonical="B"),
        ],
    )

    server, base_url = _start_server(results_dir)
    try:
        all_diff = httpx.get(f"{base_url}/api/diff?run_a=run-a&run_b=run-b").json()
        assert all_diff["shared_pairs"] == 3
        assert all_diff["summary"] == {
            "both_correct": 1,
            "a_only_correct": 1,
            "b_only_correct": 1,
            "both_wrong": 0,
        }

        only_diff = httpx.get(
            f"{base_url}/api/diff?run_a=run-a&run_b=run-b&only_differences=true"
        ).json()
        assert {p["sample_id"] for p in only_diff["pairs"]} == {"p2", "p3"}

        not_found = httpx.get(f"{base_url}/api/diff?run_a=run-a&run_b=missing")
        assert not_found.status_code == 404
    finally:
        server.shutdown()
        server.server_close()


def test_dashboard_concurrent_seeded_chaos(tmp_path: Path) -> None:
    """Deterministic-seed concurrency fuzz test exercising read-only HTTP server invariants."""
    rng = random.Random(2026)
    results_dir = tmp_path / "results"
    _write_evaluated_run(
        results_dir,
        "r1",
        [
            _make_record(f"p{i}", human_winner="A", fwd_winner="A" if i % 2 == 0 else "B", swap_canonical="A")
            for i in range(10)
        ],
    )
    _write_evaluated_run(
        results_dir,
        "r2",
        [
            _make_record(f"p{i}", human_winner="A", fwd_winner="A", swap_canonical="A" if i % 3 == 0 else "B")
            for i in range(10)
        ],
    )

    endpoints = [
        ("GET", "/api/runs", 200),
        ("GET", "/api/runs/r1", 200),
        ("GET", "/api/runs/r2/pairs?filter=flips&page=1&page_size=5", 200),
        ("GET", "/api/diff?run_a=r1&run_b=r2&only_differences=true", 200),
        ("GET", "/api/runs/nonexistent", 404),
        ("POST", "/api/runs", 405),
        ("DELETE", "/api/runs/r1", 405),
    ]
    workload = [rng.choice(endpoints) for _ in range(40)]

    server, base_url = _start_server(results_dir)
    try:
        def _hit(item: tuple[str, str, int]) -> tuple[int, int]:
            method, path, expected = item
            res = httpx.request(method, f"{base_url}{path}", timeout=5.0)
            return res.status_code, expected

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(_hit, workload))
        for actual, expected in results:
            assert actual == expected
    finally:
        server.shutdown()
        server.server_close()
