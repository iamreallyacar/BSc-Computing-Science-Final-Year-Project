"""Permanent black-box regression tests for whole-version audit fixes."""

from __future__ import annotations

import concurrent.futures
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import httpx
import pytest
from pydantic import ValidationError

from llm_judge.dashboard_data import discover_runs, query_pairs
from llm_judge.dashboard_server import create_dashboard_server
from llm_judge.datasets import (
    DatasetLoadError,
    build_helpsteer2_samples,
    build_rewardbench_v1_samples,
    build_rewardbench_v2_samples,
    load_samples,
    prepare_benchmark,
    save_samples,
)
from llm_judge.judge import run_benchmark
from llm_judge.metrics import cohens_kappa, compute_metrics
from llm_judge.report import InvalidJudgmentsError, generate_report, summarize_runs
from llm_judge.schemas import EvalRecord, PairwiseSample, SinglePassResult


def _sample(
    sid: str,
    *,
    benchmark: str = "mt-bench",
    human_winner: str = "A",
    prompt: str = "Question",
    response_a: str = "Short A",
    response_b: str = "Much longer response B",
) -> PairwiseSample:
    return PairwiseSample(
        sample_id=sid,
        benchmark=benchmark,
        prompt=prompt,
        response_a=response_a,
        response_b=response_b,
        human_winner=human_winner,
    )


def _record(
    sid: str,
    *,
    benchmark: str = "mt-bench",
    model_name: str = "m1",
    human_winner: str = "A",
    fwd: str = "A",
    swap_canonical: str = "A",
    len_a: int = 50,
    len_b: int = 150,
    category: str | None = None,
    group_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    temperature: float = 0.0,
    seed: int | None = 42,
) -> EvalRecord:
    swap_raw = (
        "invalid"
        if swap_canonical == "invalid"
        else ("tie" if swap_canonical == "tie" else ("B" if swap_canonical == "A" else "A"))
    )
    policy = "forced_choice" if benchmark.startswith("rewardbench") else "allow_tie"
    is_consistent = fwd != "invalid" and swap_canonical != "invalid" and fwd == swap_canonical
    return EvalRecord(
        sample_id=sid,
        dataset=benchmark.replace("-", "_"),
        benchmark=benchmark,
        prompt_policy=policy,
        category=category,
        group_id=group_id,
        metadata=metadata or {},
        model_name=model_name,
        temperature=temperature,
        seed=seed,
        human_winner=human_winner,
        len_a=len_a,
        len_b=len_b,
        forward=SinglePassResult(
            order="AB",
            raw_output=f'{{"winner":"{fwd}","reasoning":"fwd {sid}"}}',
            raw_winner=fwd,
            canonical_winner=fwd,
            reasoning=f"fwd {sid}",
            parse_error="err" if fwd == "invalid" else None,
            latency_sec=0.1,
        ),
        swapped=SinglePassResult(
            order="BA",
            raw_output=f'{{"winner":"{swap_raw}","reasoning":"swap {sid}"}}',
            raw_winner=swap_raw,
            canonical_winner=swap_canonical,
            reasoning=f"swap {sid}",
            parse_error="err" if swap_canonical == "invalid" else None,
            latency_sec=0.1,
        ),
        is_consistent=is_consistent,
    )


class _MockLlamaServer:
    def __init__(self, status: int = 200, winner: str = "A") -> None:
        self.status = status
        self.winner = winner
        self.requests: list[dict[str, Any]] = []
        self._lock = threading.Lock()
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path == "/health":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"status":"ok"}')
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self) -> None:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                with parent._lock:
                    parent.requests.append(body)
                self.send_response(parent.status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                if parent.status == 200:
                    payload = {
                        "choices": [
                            {
                                "message": {
                                    "content": json.dumps(
                                        {"reasoning": "ok", "winner": parent.winner}
                                    )
                                }
                            }
                        ]
                    }
                    self.wfile.write(json.dumps(payload).encode("utf-8"))
                else:
                    self.wfile.write(b'{"error":"boom"}')

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "_MockLlamaServer":
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


def _start_dashboard(results_dir: Path, data_dir: Path | None = None, host: str = "127.0.0.1"):
    srv = create_dashboard_server(results_dir, host=host, port=0, data_dir=data_dir)
    actual_host, port = srv.server_address[:2]
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    display_host = f"[{actual_host}]" if ":" in str(actual_host) else str(actual_host)
    return srv, f"http://{display_host}:{port}"


# --- H-01: Truncated trailing line & missing newline recovery ---


def test_resume_recovers_from_truncated_trailing_line_and_missing_newline(tmp_path: Path) -> None:
    samples = [_sample("s1"), _sample("s2")]
    out_path = tmp_path / "run" / "judgments.jsonl"
    out_path.parent.mkdir(parents=True)

    # Line 1 valid (without trailing newline on second test), followed by truncated line 2
    rec1 = _record("s1", model_name="m1", temperature=0.0, seed=42)
    out_path.write_text(rec1.model_dump_json() + '\n{"sample_id": "trunc', encoding="utf-8")

    with _MockLlamaServer(winner="A") as srv:
        written = run_benchmark(samples, out_path, srv.base_url, model_name="m1", temperature=0.0, seed=42)
        assert written == 1
        assert len(srv.requests) == 2

    lines = [l for l in out_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) == 2
    assert [EvalRecord.model_validate_json(l).sample_id for l in lines] == ["s1", "s2"]

    # Also test valid single record without trailing newline
    out_path2 = tmp_path / "run2" / "judgments.jsonl"
    out_path2.parent.mkdir(parents=True)
    out_path2.write_text(rec1.model_dump_json(), encoding="utf-8")
    with _MockLlamaServer(winner="A") as srv:
        written2 = run_benchmark(samples, out_path2, srv.base_url, model_name="m1", temperature=0.0, seed=42)
        assert written2 == 1
    lines2 = [l for l in out_path2.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert [EvalRecord.model_validate_json(l).sample_id for l in lines2] == ["s1", "s2"]


# --- H-02: Non-UTF-8 corrupt judgments resilience ---


def test_non_utf8_judgments_handled_by_evaluate_and_dashboard(tmp_path: Path) -> None:
    results_dir = tmp_path / "results"
    good_dir = results_dir / "good-run"
    good_dir.mkdir(parents=True)
    good_j = good_dir / "judgments.jsonl"
    good_j.write_text(_record("s1").model_dump_json() + "\n", encoding="utf-8")
    generate_report(good_j)

    bad_dir = results_dir / "bad-utf8"
    bad_dir.mkdir(parents=True)
    (bad_dir / "summary.json").write_text((good_dir / "summary.json").read_text(encoding="utf-8"), encoding="utf-8")
    bad_j = bad_dir / "judgments.jsonl"
    bad_j.write_bytes(b"\xff\xfe\x00bad")

    # CLI evaluate fails cleanly with exit 1 and Error: (no traceback)
    proc = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "evaluate", "--run", str(bad_j)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "Error:" in proc.stderr
    assert "Traceback" not in proc.stderr

    # Dashboard still serves good-run and surfaces bad-utf8 as a warning
    srv, base_url = _start_dashboard(results_dir)
    try:
        res = httpx.get(f"{base_url}/api/runs")
        assert res.status_code == 200
        body = res.json()
        assert [r["run_id"] for r in body["runs"]] == ["good-run"]
        assert any(w["run_id"] == "bad-utf8" for w in body["warnings"])
    finally:
        srv.shutdown()
        srv.server_close()


# --- M-01, M-03, M-04, M-05: Resume compatibility, locking, stale summary, mixed benchmarks ---


def test_resume_rejects_mismatched_config_and_invalidates_stale_summary(tmp_path: Path) -> None:
    s1, s2 = _sample("s1"), _sample("s2")
    out_path = tmp_path / "run" / "judgments.jsonl"

    with _MockLlamaServer(winner="A") as srv:
        run_benchmark([s1], out_path, srv.base_url, model_name="m1", temperature=0.0, seed=42)
        generate_report(out_path)
        assert (out_path.parent / "summary.json").exists()

        # Mismatched temperature must fail cleanly
        with pytest.raises(ValueError, match="mismatched configuration"):
            run_benchmark([s1, s2], out_path, srv.base_url, model_name="m1", temperature=0.7, seed=42)

        # Matching config resumes and invalidates stale summary.json/summary.md
        written = run_benchmark([s1, s2], out_path, srv.base_url, model_name="m1", temperature=0.0, seed=42)
        assert written == 1
        assert not (out_path.parent / "summary.json").exists()
        assert not (out_path.parent / "summary.md").exists()


def test_concurrent_runs_do_not_duplicate_records(tmp_path: Path) -> None:
    samples = [_sample(f"s{i}") for i in range(4)]
    out_path = tmp_path / "race" / "judgments.jsonl"

    with _MockLlamaServer(winner="A") as srv:
        def _run() -> int:
            return run_benchmark(samples, out_path, srv.base_url, model_name="m1", seed=42)

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_run)
            f2 = pool.submit(_run)
            total_written = f1.result() + f2.result()

    lines = [l for l in out_path.read_text(encoding="utf-8").splitlines() if l.strip()]
    assert total_written == 4
    assert len(lines) == 4
    assert len({EvalRecord.model_validate_json(l).sample_id for l in lines}) == 4


def test_evaluate_rejects_mixed_benchmarks_and_duplicates(tmp_path: Path) -> None:
    mixed_path = tmp_path / "mixed.jsonl"
    mixed_path.write_text(
        _record("s1", benchmark="mt-bench").model_dump_json()
        + "\n"
        + _record("s2", benchmark="rewardbench-v1").model_dump_json()
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(InvalidJudgmentsError, match="Mixed benchmarks"):
        generate_report(mixed_path)

    dup_path = tmp_path / "dup.jsonl"
    dup_path.write_text(
        _record("s1").model_dump_json() + "\n" + _record("s1").model_dump_json() + "\n",
        encoding="utf-8",
    )
    with pytest.raises(InvalidJudgmentsError, match="Duplicate sample_id"):
        generate_report(dup_path)


# --- M-06 & M-07: Length bias common subset, Cohen's kappa, RB2 partial groups ---


def test_length_bias_common_subset_and_cohens_kappa_known_values() -> None:
    # Known Cohen's kappa:
    # 1. Inverted binary labels -> kappa = -1.0
    assert cohens_kappa(["A", "B"], ["B", "A"]) == pytest.approx(-1.0)
    # 2. Chance-level agreement: y_true=[A,A,B,B], y_pred=[A,B,A,B] -> obs=0.5, exp=0.5 -> kappa=0.0
    assert cohens_kappa(["A", "A", "B", "B"], ["A", "B", "A", "B"]) == pytest.approx(0.0)

    # Known length bias on common eligible subset (human non-tie, judge valid non-tie, len_a != len_b):
    records = [
        # Eligible 1: B is longer; human=B (longer), judge=B (longer)
        _record("l1", human_winner="B", fwd="B", swap_canonical="B", len_a=50, len_b=200),
        # Eligible 2: B is longer; human=B (longer), judge=A (shorter)
        _record("l2", human_winner="B", fwd="A", swap_canonical="A", len_a=50, len_b=200),
        # Eligible 3: B is longer; human=A (shorter), judge=A (shorter)
        _record("l3", human_winner="A", fwd="A", swap_canonical="A", len_a=50, len_b=200),
        # Excluded (judge tie): must NOT inflate human denominator
        _record("l4", human_winner="A", fwd="tie", swap_canonical="tie", len_a=50, len_b=200),
        # Excluded (human tie): must NOT inflate judge denominator
        _record("l5", human_winner="tie", fwd="B", swap_canonical="B", len_a=50, len_b=200),
    ]
    summary = compute_metrics(records)
    lb = summary["length_bias"]
    assert lb["num_eligible"] == 3
    assert lb["human_picks_longer_rate"] == round(2 / 3, 4)
    assert lb["judge_picks_longer_rate"] == round(1 / 3, 4)
    assert lb["length_bias_delta"] == round(1 / 3 - 2 / 3, 4)


def test_rewardbench_v2_excludes_partial_and_ungrouped_prompts() -> None:
    records = [
        # Complete 3-pair group (all correct)
        _record("g1-0", benchmark="rewardbench-v2", human_winner="A", fwd="A", swap_canonical="A", category="math", group_id="g1"),
        _record("g1-1", benchmark="rewardbench-v2", human_winner="B", fwd="B", swap_canonical="B", category="math", group_id="g1"),
        _record("g1-2", benchmark="rewardbench-v2", human_winner="A", fwd="A", swap_canonical="A", category="math", group_id="g1"),
        # Partial 1-pair group (must NOT count as a passed prompt)
        _record("g2-0", benchmark="rewardbench-v2", human_winner="A", fwd="A", swap_canonical="A", category="math", group_id="g2"),
        # Ungrouped record (must NOT count as a passed prompt)
        _record("g3-0", benchmark="rewardbench-v2", human_winner="A", fwd="A", swap_canonical="A", category="math", group_id=None),
    ]
    bm = compute_metrics(records)["benchmark_metrics"]
    assert bm["total_prompts"] == 1
    assert bm["incomplete_groups"] == 2
    assert bm["overall_prompt_accuracy"] == 1.0

    # Loader skips rows that don't have exactly 3 rejected responses
    rows = [
        {"id": "bad", "subset": "Math", "prompt": "Q", "chosen": ["C"], "rejected": ["R1", "R2"]},
        {"id": "ok", "subset": "Math", "prompt": "Q2", "chosen": ["C"], "rejected": ["R1", "R2", "R3"]},
    ]
    samples = build_rewardbench_v2_samples(rows, limit=None, seed=1)
    assert len(samples) == 3
    assert {s.group_id for s in samples} == {"rb2-ok"}


# --- M-09: Schema cross-field validation ---


def test_schema_cross_field_validators() -> None:
    with pytest.raises(ValidationError):
        PairwiseSample(
            sample_id="p1",
            benchmark="not-a-benchmark",
            prompt="Q",
            response_a="A",
            response_b="B",
            human_winner="A",
        )
    with pytest.raises(ValidationError):
        PairwiseSample(
            sample_id="p1",
            prompt="Q",
            response_a="A",
            response_b="B",
            human_winner="A",
            ground_truth="B",
        )
    with pytest.raises(ValidationError):
        PairwiseSample(
            sample_id="p1",
            turn=2,
            prompt="Q2",
            response_a="A2",
            response_b="B2",
            human_winner="A",
        )
    with pytest.raises(ValidationError):
        EvalRecord(
            sample_id="e1",
            dataset="mt_bench",
            model_name="m1",
            human_winner="A",
            len_a=10,
            len_b=10,
            forward=SinglePassResult(order="AB", raw_winner="A", canonical_winner="A", latency_sec=0.1),
            swapped=SinglePassResult(order="BA", raw_winner="B", canonical_winner="A", latency_sec=0.1),
            is_consistent=False,
        )


# --- M-10, Phase 1 #3, M-15, M-16, L-01, L-09, L-10: Dashboard contracts, security, pagination ---


def test_dashboard_ui_contract_security_pagination_and_warnings(tmp_path: Path) -> None:
    results_dir = tmp_path / "results"
    data_dir = tmp_path / "data"
    data_dir.mkdir(parents=True)

    # HelpSteer2 run + mismatched ground-truth sample in data_dir + corrupt jsonl in data_dir
    hs_dir = results_dir / "hs-run"
    hs_dir.mkdir(parents=True)
    hs_records = [
        _record("hs-1", benchmark="helpsteer2", human_winner="A", fwd="A", swap_canonical="A", metadata={"preference_strength": -3}),
        _record("hs-2", benchmark="helpsteer2", human_winner="B", fwd="A", swap_canonical="A", metadata={"preference_strength": 1}),
    ]
    (hs_dir / "judgments.jsonl").write_text("\n".join(r.model_dump_json() for r in hs_records) + "\n", encoding="utf-8")
    generate_report(hs_dir / "judgments.jsonl")

    # Second run on different benchmark sharing sample_id "hs-1" (must NOT pair in diff)
    mt_dir = results_dir / "mt-run"
    mt_dir.mkdir(parents=True)
    (mt_dir / "judgments.jsonl").write_text(_record("hs-1", benchmark="mt-bench").model_dump_json() + "\n", encoding="utf-8")
    generate_report(mt_dir / "judgments.jsonl")

    # Corrupt summary.json with XSS payload in num_samples
    xss_dir = results_dir / "xss-run"
    xss_dir.mkdir(parents=True)
    bad_summary = json.loads((hs_dir / "summary.json").read_text(encoding="utf-8"))
    bad_summary["num_samples"] = "<img src=x onerror=alert(1)>"
    (xss_dir / "summary.json").write_text(json.dumps(bad_summary), encoding="utf-8")
    (xss_dir / "judgments.jsonl").write_text(_record("x1").model_dump_json() + "\n", encoding="utf-8")

    # Reseeded sample with inverted human_winner (B instead of A) + corrupt dataset file
    save_samples([_sample("hs-1", benchmark="helpsteer2", human_winner="B", prompt="Swapped prompt")], data_dir / "hs.jsonl")
    (data_dir / "corrupt.jsonl").write_text("{broken\n", encoding="utf-8")

    # Verify app.js contract against real HelpSteer2 API payload
    app_js = Path("src/llm_judge/static/app.js").read_text(encoding="utf-8")
    assert "bm.by_preference_strength" in app_js
    assert "bm.per_strength" not in app_js
    assert "getValue: (r) => r.agreement?.forward_cohens_kappa ?? 0" in app_js

    srv, base_url = _start_dashboard(results_dir, data_dir=data_dir)
    try:
        # Host header DNS-rebinding protection (M-16) + security headers
        forb = httpx.get(f"{base_url}/api/runs", headers={"Host": "attacker.example:8501"})
        assert forb.status_code == 403

        runs_res = httpx.get(f"{base_url}/api/runs")
        assert runs_res.status_code == 200
        assert runs_res.headers.get("X-Content-Type-Options") == "nosniff"
        assert "default-src 'self'" in runs_res.headers.get("Content-Security-Policy", "")
        runs_body = runs_res.json()
        assert {r["run_id"] for r in runs_body["runs"]} == {"hs-run", "mt-run"}
        warn_ids = {w["run_id"] for w in runs_body["warnings"]}
        assert "xss-run" in warn_ids
        assert "dataset:corrupt.jsonl" in warn_ids

        # HelpSteer2 API payload has by_preference_strength matching app.js
        detail = httpx.get(f"{base_url}/api/runs/hs-run").json()
        assert "by_preference_strength" in detail["benchmark_metrics"]

        # Reseeded sample with flipped truth must NOT attach inverted text (M-08)
        pairs = httpx.get(f"{base_url}/api/runs/hs-run/pairs?page=99&page_size=1").json()
        assert pairs["page"] == 2  # clamped to total_pages
        assert pairs["total_pages"] == 2
        p1 = httpx.get(f"{base_url}/api/runs/hs-run/pairs?search=hs-1").json()
        assert p1["total"] == 1
        assert p1["items"][0]["has_text"] is False

        # Invalid filter / page params return 400 (L-10)
        assert httpx.get(f"{base_url}/api/runs/hs-run/pairs?filter=flip").status_code == 400
        assert httpx.get(f"{base_url}/api/runs/hs-run/pairs?page=0").status_code == 400
        assert httpx.get(f"{base_url}/api/runs/hs-run/pairs?page=abc").status_code == 400

        # Cross-benchmark diff must NOT pair different benchmarks (M-08) and supports pagination (M-15)
        diff = httpx.get(f"{base_url}/api/diff?run_a=hs-run&run_b=mt-run&page=1&page_size=1").json()
        assert diff["shared_pairs"] == 0
        assert diff["page"] == 1
        assert diff["total_pages"] == 1
    finally:
        srv.shutdown()
        srv.server_close()


# --- M-11, M-12, M-13, L-01, L-03, L-04: CLI error paths & lazy datasets import ---


def test_cli_error_paths_and_lazy_datasets_import(tmp_path: Path) -> None:
    # 1. prepare --limit 0 fails cleanly without traceback
    p_lim = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "prepare", "--limit", "0"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_lim.returncode == 1
    assert "Error:" in p_lim.stderr and "Traceback" not in p_lim.stderr

    # 2. run with path-traversal --name fails cleanly
    p_name = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "run", "--name", "../escape", "--data", str(tmp_path / "x.jsonl")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_name.returncode == 1
    assert "Error:" in p_name.stderr and "Traceback" not in p_name.stderr

    # 3. run with empty dataset fails cleanly
    empty_data = tmp_path / "empty.jsonl"
    empty_data.write_text("", encoding="utf-8")
    p_empty = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "run", "--name", "empty-test", "--data", str(empty_data), "--results-dir", str(tmp_path / "res")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_empty.returncode == 1
    assert "Error:" in p_empty.stderr and "Traceback" not in p_empty.stderr

    # 4. run with invalid base-url fails cleanly
    valid_data = tmp_path / "valid.jsonl"
    save_samples([_sample("s1")], valid_data)
    p_url = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "run", "--name", "bad-url", "--data", str(valid_data), "--base-url", "http://127.0.0.1:notaport", "--results-dir", str(tmp_path / "res")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_url.returncode == 1
    assert "Error:" in p_url.stderr and "Traceback" not in p_url.stderr

    # 5. run with HTTP 500 mid-run fails cleanly without traceback
    with _MockLlamaServer(status=500) as srv:
        p_500 = subprocess.run(
            [sys.executable, "-m", "llm_judge.cli", "run", "--name", "err500", "--data", str(valid_data), "--base-url", srv.base_url, "--results-dir", str(tmp_path / "res")],
            capture_output=True,
            text=True,
            check=False,
        )
        assert p_500.returncode == 1
        assert "Error:" in p_500.stderr and "Traceback" not in p_500.stderr

    # 6. dashboard --port 70000 fails cleanly
    p_port = subprocess.run(
        [sys.executable, "-m", "llm_judge.cli", "dashboard", "--port", "70000"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_port.returncode == 1
    assert "Error:" in p_port.stderr and "Traceback" not in p_port.stderr

    # 7. summarize with incomplete summary.json fails cleanly (L-01)
    bad_sum = tmp_path / "bad_summary.json"
    bad_sum.write_text('{"agreement": {}}', encoding="utf-8")
    with pytest.raises(InvalidJudgmentsError):
        summarize_runs([bad_sum])

    # 8. Lazy HF datasets import: importing dashboard_server does not import `datasets` (L-03)
    p_lazy = subprocess.run(
        [sys.executable, "-c", "import sys, llm_judge.dashboard_server; assert 'datasets' not in sys.modules"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert p_lazy.returncode == 0, p_lazy.stderr


# --- M-12 & M-17: Offline prepare_* loaders and RB2 limit < 3 ---


def test_prepare_benchmark_offline_loaders_and_rb2_small_limit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    rb1_rows = [
        {"id": "1", "subset": "donotanswer", "prompt": "P1", "chosen": "Good", "rejected": "Bad"},
    ]
    rb2_rows = [
        {"id": "1", "subset": "Math", "prompt": "P2", "chosen": ["Good"], "rejected": ["B1", "B2", "B3"]},
    ]
    hs2_rows = [
        {"id": "1", "prompt": "P3", "response_1": "R1", "response_2": "R2", "preference_strength": -3},
    ]

    monkeypatch.setattr("llm_judge.datasets.rewardbench_v1.load_dataset", lambda *_a, **_k: rb1_rows)
    monkeypatch.setattr("llm_judge.datasets.rewardbench_v2.load_dataset", lambda *_a, **_k: rb2_rows)
    monkeypatch.setattr("llm_judge.datasets.helpsteer2.load_dataset", lambda *_a, **_k: hs2_rows)

    out_rb1 = tmp_path / "rb1.jsonl"
    s_rb1 = prepare_benchmark("rewardbench-v1", out_rb1, limit=1, seed=42)
    assert len(s_rb1) == 1
    # Verify chosen/winner slot alignment
    assert (s_rb1[0].response_a == "Good" and s_rb1[0].human_winner == "A") or (
        s_rb1[0].response_b == "Good" and s_rb1[0].human_winner == "B"
    )
    assert load_samples(out_rb1) == s_rb1

    # RB2 limit=2 (< group size 3) raises clear error instead of writing 0-byte file
    with pytest.raises(ValueError, match="minimum prompt group size"):
        prepare_benchmark("rewardbench-v2", tmp_path / "rb2_small.jsonl", limit=2, seed=42)

    out_rb2 = tmp_path / "rb2.jsonl"
    s_rb2 = prepare_benchmark("rewardbench-v2", out_rb2, limit=3, seed=42)
    assert len(s_rb2) == 3
    for s in s_rb2:
        assert (s.response_a == "Good" and s.human_winner == "A") or (
            s.response_b == "Good" and s.human_winner == "B"
        )

    out_hs2 = tmp_path / "hs2.jsonl"
    s_hs2 = prepare_benchmark("helpsteer2", out_hs2, limit=1, seed=42)
    assert len(s_hs2) == 1
    assert s_hs2[0].response_a == "R1" and s_hs2[0].response_b == "R2" and s_hs2[0].human_winner == "A"
