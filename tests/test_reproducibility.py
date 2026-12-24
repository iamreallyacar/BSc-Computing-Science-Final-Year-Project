import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from llm_judge.datasets.mt_bench import build_mt_bench_samples, save_samples


def _sample_mt_bench_rows() -> list[dict]:
    rows: list[dict] = []
    for qid in range(1, 7):
        rows.append(
            {
                "question_id": qid,
                "model_a": "model-alpha",
                "model_b": "model-beta",
                "winner": "model_a" if qid % 2 == 1 else "model_b",
                "judge": "human_1",
                "turn": 1,
                "conversation_a": [
                    {"role": "user", "content": f"Question {qid}"},
                    {"role": "assistant", "content": f"Alpha answer {qid}"},
                ],
                "conversation_b": [
                    {"role": "user", "content": f"Question {qid}"},
                    {"role": "assistant", "content": f"Beta answer {qid} with extra detail"},
                ],
            }
        )
    return rows


class _DeterministicJudgeHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def do_GET(self) -> None:
        if self.path == "/health":
            body = json.dumps({"status": "ok"}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(length).decode("utf-8"))
        user_msg = payload["messages"][-1]["content"]
        verdict = "A" if "Alpha answer" in user_msg.split("Assistant B")[0] else "B"
        response = {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "reasoning": "Deterministic mock judge.",
                                "winner": verdict,
                            }
                        )
                    }
                }
            ]
        }
        body = json.dumps(response).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def test_prepare_same_seed_and_limit_produces_identical_bytes(tmp_path: Path) -> None:
    rows = _sample_mt_bench_rows()
    out1 = tmp_path / "run1.jsonl"
    out2 = tmp_path / "run2.jsonl"

    save_samples(build_mt_bench_samples(rows, limit=4, seed=123), out1)
    save_samples(build_mt_bench_samples(rows, limit=4, seed=123), out2)

    assert out1.read_bytes() == out2.read_bytes()


def test_end_to_end_cli_and_identical_evaluation_reproducibility(tmp_path: Path) -> None:
    data_path = tmp_path / "mt_bench.jsonl"
    save_samples(build_mt_bench_samples(_sample_mt_bench_rows(), limit=3, seed=42), data_path)
    results_dir = tmp_path / "results"

    server = HTTPServer(("127.0.0.1", 0), _DeterministicJudgeHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        run_proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "llm_judge.cli",
                "run",
                "--name",
                "e2e-judge",
                "--base-url",
                f"http://127.0.0.1:{port}",
                "--data",
                str(data_path),
                "--results-dir",
                str(results_dir),
                "--seed",
                "42",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert run_proc.returncode == 0, run_proc.stderr
    finally:
        server.shutdown()
        server.server_close()

    judgments_path = results_dir / "e2e-judge" / "judgments.jsonl"
    assert judgments_path.exists()

    eval_cmd = [
        sys.executable,
        "-m",
        "llm_judge.cli",
        "evaluate",
        "--run",
        str(judgments_path),
    ]

    eval1 = subprocess.run(eval_cmd, capture_output=True, text=True, check=False)
    assert eval1.returncode == 0, eval1.stderr
    summary_json_1 = (results_dir / "e2e-judge" / "summary.json").read_bytes()
    summary_md_1 = (results_dir / "e2e-judge" / "summary.md").read_bytes()

    eval2 = subprocess.run(eval_cmd, capture_output=True, text=True, check=False)
    assert eval2.returncode == 0, eval2.stderr
    summary_json_2 = (results_dir / "e2e-judge" / "summary.json").read_bytes()
    summary_md_2 = (results_dir / "e2e-judge" / "summary.md").read_bytes()

    assert eval1.stdout == eval2.stdout
    assert summary_json_1 == summary_json_2
    assert summary_md_1 == summary_md_2
    assert b"# Judge Evaluation Report: `e2e-judge`" in summary_md_1
