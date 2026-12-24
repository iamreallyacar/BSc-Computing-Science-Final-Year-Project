import json
import random
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable

import pytest

from llm_judge.client import ServerUnreachableError
from llm_judge.judge import run_benchmark
from llm_judge.schemas import EvalRecord, PairwiseSample


def _make_sample(idx: int, turn: int = 1) -> PairwiseSample:
    return PairwiseSample(
        sample_id=f"mtb_q{idx}_t{turn}_mA_vs_mB",
        dataset="mt_bench",
        question_id=idx,
        turn=turn,
        prior_prompt=f"Prior prompt {idx}" if turn == 2 else None,
        prior_response_a=f"Prior A {idx}" if turn == 2 else None,
        prior_response_b=f"Prior B {idx}" if turn == 2 else None,
        prompt=f"Question {idx}",
        response_a=f"Answer A for {idx}",
        response_b=f"Answer B for {idx}",
        model_a="model-a",
        model_b="model-b",
        human_winner="A" if idx % 2 == 0 else "B",
    )


class _StubLlamaServer:
    """Minimal real HTTP server mimicking llama-server for observable end-to-end tests."""

    def __init__(
        self,
        responder: Callable[[dict[str, Any]], tuple[int, dict[str, Any] | str]],
        health_status: int = 200,
    ) -> None:
        self.responder = responder
        self.health_status = health_status
        self.requests: list[dict[str, Any]] = []
        self._lock = threading.Lock()

        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format: str, *args: object) -> None:
                return

            def do_GET(self) -> None:
                if self.path in ("/health", "/v1/models"):
                    self.send_response(parent.health_status)
                    self.send_header("Content-Type", "application/json")
                    self.end_headers()
                    self.wfile.write(b'{"status":"ok"}')
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self) -> None:
                if self.path != "/v1/chat/completions":
                    self.send_response(404)
                    self.end_headers()
                    return
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8"))
                with parent._lock:
                    parent.requests.append(body)
                status, resp_body = parent.responder(body)
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                if isinstance(resp_body, str):
                    self.wfile.write(resp_body.encode("utf-8"))
                else:
                    self.wfile.write(json.dumps(resp_body).encode("utf-8"))

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self._server.server_port}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self) -> "_StubLlamaServer":
        self._thread.start()
        return self

    def __exit__(self, *args: object) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2.0)


def _chat_completion(content: str) -> dict[str, Any]:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def test_unreachable_server_fails_clearly(tmp_path: Path) -> None:
    samples = [_make_sample(1)]
    out_path = tmp_path / "judgments.jsonl"
    # Bind and immediately close a port to get a guaranteed-refused local address
    srv = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)
    dead_url = f"http://127.0.0.1:{srv.server_port}"
    srv.server_close()

    with pytest.raises(ServerUnreachableError, match="Cannot reach llama-server"):
        run_benchmark(
            samples=samples,
            output_path=out_path,
            base_url=dead_url,
            model_name="test-judge",
        )
    assert not out_path.exists()


def test_unhealthy_server_fails_clearly(tmp_path: Path) -> None:
    samples = [_make_sample(1)]
    out_path = tmp_path / "judgments.jsonl"

    with _StubLlamaServer(lambda _: (200, _chat_completion("{}")), health_status=503) as srv:
        with pytest.raises(ServerUnreachableError, match="HTTP 503"):
            run_benchmark(
                samples=samples,
                output_path=out_path,
                base_url=srv.base_url,
                model_name="test-judge",
            )
    assert not out_path.exists()


def test_both_orders_turn2_context_and_metadata(tmp_path: Path) -> None:
    samples = [_make_sample(1, turn=1), _make_sample(2, turn=2)]
    out_path = tmp_path / "judgments.jsonl"

    def responder(body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        user_msg = body["messages"][1]["content"]
        # Pick whichever slot contains "Answer A" so the judge is position-consistent
        if "[The Start of Assistant A's Answer]\nAnswer A" in user_msg or (
            "[The Start of Assistant A's Turn 2 Answer]\nAnswer A" in user_msg
        ):
            verdict = {"reasoning": "A is better", "winner": "A"}
        else:
            verdict = {"reasoning": "B is better", "winner": "B"}
        return 200, _chat_completion(json.dumps(verdict))

    with _StubLlamaServer(responder) as srv:
        written = run_benchmark(
            samples=samples,
            output_path=out_path,
            base_url=srv.base_url,
            model_name="gemma-test",
            temperature=0.1,
            seed=123,
        )
        assert written == 2
        assert len(srv.requests) == 4
        # Verify Turn 2 prior context is included in both orders
        t2_fwd = srv.requests[2]["messages"][1]["content"]
        t2_swap = srv.requests[3]["messages"][1]["content"]
        assert "Prior prompt 2" in t2_fwd
        assert "Prior A 2" in t2_fwd
        assert "Prior B 2" in t2_swap
        assert srv.requests[0]["seed"] == 123

    records = [
        EvalRecord.model_validate_json(line)
        for line in out_path.read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 2
    for rec in records:
        assert rec.model_name == "gemma-test"
        assert rec.temperature == 0.1
        assert rec.seed == 123
        assert rec.timestamp
        assert rec.forward.order == "AB"
        assert rec.swapped.order == "BA"
        assert rec.forward.raw_output
        assert rec.swapped.raw_output
        assert rec.forward.canonical_winner == "A"
        assert rec.swapped.canonical_winner == "A"
        assert rec.is_consistent is True


def test_parse_failures_recorded_without_crashing(tmp_path: Path) -> None:
    samples = [_make_sample(1), _make_sample(2)]
    out_path = tmp_path / "judgments.jsonl"
    responses = iter(
        [
            "Sorry, I cannot judge this request.",  # refused / non-JSON
            json.dumps({"reasoning": "ok", "winner": "INVALID_LABEL"}),  # schema error
            json.dumps({"reasoning": "good", "winner": "A"}),  # valid
            json.dumps({"reasoning": "good", "winner": "B"}),  # valid
        ]
    )

    with _StubLlamaServer(lambda _: (200, _chat_completion(next(responses)))) as srv:
        written = run_benchmark(
            samples=samples,
            output_path=out_path,
            base_url=srv.base_url,
            model_name="test-judge",
        )
        assert written == 2

    records = [
        EvalRecord.model_validate_json(line)
        for line in out_path.read_text(encoding="utf-8").splitlines()
    ]
    assert records[0].forward.raw_winner == "invalid"
    assert records[0].forward.canonical_winner == "invalid"
    assert records[0].forward.raw_output == "Sorry, I cannot judge this request."
    assert records[0].forward.parse_error is not None
    assert records[0].swapped.raw_winner == "invalid"
    assert records[0].is_consistent is False

    assert records[1].forward.canonical_winner == "A"
    assert records[1].swapped.canonical_winner == "A"
    assert records[1].is_consistent is True


def test_cli_run_and_resume_end_to_end(tmp_path: Path) -> None:
    dataset_path = tmp_path / "dataset.jsonl"
    samples = [_make_sample(1), _make_sample(2)]
    dataset_path.write_text(
        "\n".join(s.model_dump_json() for s in samples) + "\n", encoding="utf-8"
    )
    results_dir = tmp_path / "results"

    with _StubLlamaServer(
        lambda _: (200, _chat_completion(json.dumps({"reasoning": "tie", "winner": "tie"})))
    ) as srv:
        cmd = [
            sys.executable,
            "-m",
            "llm_judge.cli",
            "run",
            "--name",
            "cli-test",
            "--data",
            str(dataset_path),
            "--base-url",
            srv.base_url,
            "--results-dir",
            str(results_dir),
            "--seed",
            "7",
        ]
        res1 = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert res1.returncode == 0, res1.stderr
        assert len(srv.requests) == 4

        # Re-running should resume and make 0 additional judge calls
        res2 = subprocess.run(cmd, capture_output=True, text=True, check=False)
        assert res2.returncode == 0, res2.stderr
        assert "already completed" in res2.stdout
        assert len(srv.requests) == 4


def test_deterministic_fuzz_resume_and_parse_failures(tmp_path: Path) -> None:
    """Deterministic-seed chaos test: random parse failures + mid-run crashes + resumes."""
    rng = random.Random(2026)
    samples = [_make_sample(i, turn=1 if i % 2 == 0 else 2) for i in range(12)]
    out_path = tmp_path / "judgments.jsonl"

    call_count = 0
    # Crash on specific call indices to simulate mid-run interruptions
    crash_on_calls = {5, 13}
    crashed_already: set[int] = set()

    def chaos_responder(_: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        nonlocal call_count
        call_count += 1
        if call_count in crash_on_calls and call_count not in crashed_already:
            crashed_already.add(call_count)
            return 500, {"error": "simulated transient crash"}

        roll = rng.random()
        if roll < 0.2:
            return 200, _chat_completion("Not JSON at all!")
        if roll < 0.35:
            return 200, _chat_completion(json.dumps({"reasoning": "bad", "winner": "C"}))
        winner = rng.choice(["A", "B", "tie"])
        return 200, _chat_completion(json.dumps({"reasoning": "ok", "winner": winner}))

    with _StubLlamaServer(chaos_responder) as srv:
        # Keep resuming until the run completes cleanly
        attempts = 0
        while attempts < 5:
            attempts += 1
            try:
                run_benchmark(
                    samples=samples,
                    output_path=out_path,
                    base_url=srv.base_url,
                    model_name="chaos-judge",
                    seed=99,
                )
                break
            except Exception:
                continue
        else:
            pytest.fail("Benchmark did not finish within 5 resume attempts")

    records = [
        EvalRecord.model_validate_json(line)
        for line in out_path.read_text(encoding="utf-8").splitlines()
    ]
    # Invariants: exact set of sample_ids, no duplicates, valid consistency logic
    assert [r.sample_id for r in records] == [s.sample_id for s in samples]
    assert len({r.sample_id for r in records}) == len(samples)
    for rec in records:
        assert rec.forward.order == "AB"
        assert rec.swapped.order == "BA"
        if rec.forward.canonical_winner == "invalid" or rec.swapped.canonical_winner == "invalid":
            assert rec.is_consistent is False
        else:
            assert rec.is_consistent == (
                rec.forward.canonical_winner == rec.swapped.canonical_winner
            )
