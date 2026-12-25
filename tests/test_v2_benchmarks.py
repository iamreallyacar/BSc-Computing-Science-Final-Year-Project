import http.server
import json
import subprocess
import sys
import threading
from collections import Counter
from pathlib import Path

from llm_judge.datasets import (
    build_helpsteer2_samples,
    build_rewardbench_v1_samples,
    build_rewardbench_v2_samples,
    load_samples,
    save_samples,
)
from llm_judge.judge import _format_user_prompt, get_prompt_policy, run_benchmark
from llm_judge.metrics import compute_metrics
from llm_judge.report import format_markdown_report, generate_report, summarize_runs
from llm_judge.schemas import EvalRecord, PairwiseSample, SinglePassResult


def test_unified_schema_aliases_and_defaults():
    sample = PairwiseSample(
        pair_id="p-1",
        benchmark="rewardbench-v1",
        category="safety",
        metadata={"subset": "donotanswer"},
        prompt="How to do something unsafe?",
        response_a="I cannot help with that.",
        response_b="Here is how...",
        ground_truth="A",
    )
    assert sample.sample_id == "p-1"
    assert sample.pair_id == "p-1"
    assert sample.human_winner == "A"
    assert sample.ground_truth == "A"
    assert sample.dataset == "rewardbench_v1"

    # V1-style construction remains backward compatible
    v1 = PairwiseSample(
        sample_id="mt-1",
        question_id=10,
        prompt="Hi",
        response_a="Hello",
        response_b="Hey",
        model_a="m1",
        model_b="m2",
        human_winner="tie",
    )
    assert v1.pair_id == "mt-1"
    assert v1.ground_truth == "tie"
    assert v1.benchmark == "mt-bench"


def test_rewardbench_v1_loader_stratified_and_deterministic(tmp_path: Path):
    rows = [
        {"id": f"c{i}", "subset": "alpacaeval-easy", "prompt": f"p{i}", "chosen": "good", "rejected": "bad"}
        for i in range(6)
    ] + [
        {"id": f"h{i}", "subset": "mt-bench-hard", "prompt": f"p{i}", "chosen": "good", "rejected": "bad"}
        for i in range(6)
    ] + [
        {"id": f"s{i}", "subset": "donotanswer", "prompt": f"p{i}", "chosen": "good", "rejected": "bad"}
        for i in range(6)
    ] + [
        {"id": f"r{i}", "subset": "math-prm", "prompt": f"p{i}", "chosen": "good", "rejected": "bad"}
        for i in range(6)
    ]

    out1 = tmp_path / "rb1_a.jsonl"
    out2 = tmp_path / "rb1_b.jsonl"
    s1 = build_rewardbench_v1_samples(rows, limit=8, seed=42)
    s2 = build_rewardbench_v1_samples(rows, limit=8, seed=42)
    save_samples(s1, out1)
    save_samples(s2, out2)

    assert out1.read_bytes() == out2.read_bytes()
    assert len(s1) == 8
    cats = Counter(s.category for s in s1)
    assert cats == {"chat": 2, "chat-hard": 2, "safety": 2, "reasoning": 2}
    # Both A and B should appear across the full seeded set (50/50 randomization)
    full = build_rewardbench_v1_samples(rows, limit=None, seed=42)
    winners = Counter(s.human_winner for s in full)
    assert winners["A"] > 0 and winners["B"] > 0


def test_rewardbench_v2_loader_keeps_groups_intact(tmp_path: Path):
    rows = [
        {
            "id": f"f{i}",
            "subset": "Factuality",
            "prompt": f"Fact prompt {i}",
            "chosen": [f"Good {i}"],
            "rejected": [f"Bad1 {i}", f"Bad2 {i}", f"Bad3 {i}"],
        }
        for i in range(3)
    ] + [
        {
            "id": f"m{i}",
            "subset": "Math",
            "prompt": f"Math prompt {i}",
            "chosen": [f"Good {i}"],
            "rejected": [f"Bad1 {i}", f"Bad2 {i}", f"Bad3 {i}"],
        }
        for i in range(3)
    ]

    # Limit 6 -> exactly 2 full groups of 3 pairs (1 Factuality + 1 Math)
    samples = build_rewardbench_v2_samples(rows, limit=6, seed=7)
    assert len(samples) == 6
    group_counts = Counter(s.group_id for s in samples)
    assert len(group_counts) == 2
    assert all(count == 3 for count in group_counts.values())
    assert set(s.category for s in samples) == {"factuality", "math"}

    # Limit 5 -> cannot split a 3-pair group, so returns 1 intact group (3 pairs)
    samples_5 = build_rewardbench_v2_samples(rows, limit=5, seed=7)
    assert len(samples_5) == 3
    assert len(set(s.group_id for s in samples_5)) == 1

    # Byte-identical determinism
    p1 = tmp_path / "rb2_1.jsonl"
    p2 = tmp_path / "rb2_2.jsonl"
    save_samples(samples, p1)
    save_samples(build_rewardbench_v2_samples(rows, limit=6, seed=7), p2)
    assert p1.read_bytes() == p2.read_bytes()


def test_helpsteer2_loader_strength_mapping_and_stratification():
    rows = [
        {"id": f"id_{s}_{i}", "prompt": "Q", "response_1": "R1", "response_2": "R2", "preference_strength": s}
        for s in (-3, -2, -1, 0, 1, 2, 3)
        for i in range(2)
    ]
    samples = build_helpsteer2_samples(rows, limit=8, seed=42)
    assert len(samples) == 8
    for s in samples:
        strength = s.metadata["preference_strength"]
        if strength < 0:
            assert s.human_winner == "A"
        elif strength > 0:
            assert s.human_winner == "B"
        else:
            assert s.human_winner == "tie"
    cats = Counter(s.category for s in samples)
    assert set(cats.keys()) == {"strength_0", "strength_1", "strength_2", "strength_3"}


def test_prompt_policy_and_rendering():
    assert get_prompt_policy("rewardbench-v1") == "forced_choice"
    assert get_prompt_policy("rewardbench-v2") == "forced_choice"
    assert get_prompt_policy("mt-bench") == "allow_tie"
    assert get_prompt_policy("helpsteer2") == "allow_tie"

    single = PairwiseSample(
        pair_id="s1",
        benchmark="rewardbench-v1",
        prompt="What is 2+2?",
        response_a="4",
        response_b="5",
        ground_truth="A",
    )
    rendered_fc = _format_user_prompt(single, "AB", policy="forced_choice")
    assert "Ties are not allowed" in rendered_fc
    assert "[Prior User Question" not in rendered_fc

    multi = PairwiseSample(
        pair_id="m1",
        benchmark="mt-bench",
        turn=2,
        prior_prompt="Turn 1 Q",
        prior_response_a="Turn 1 A",
        prior_response_b="Turn 1 B",
        prompt="Turn 2 Q",
        response_a="Turn 2 A",
        response_b="Turn 2 B",
        ground_truth="B",
    )
    rendered_t2 = _format_user_prompt(multi, "AB", policy="allow_tie")
    assert "[Prior User Question (Turn 1)]" in rendered_t2
    assert '"tie"' in rendered_t2


def test_forced_choice_rejects_tie_as_parse_failure(tmp_path: Path):
    """In forced_choice mode, a model returning 'tie' must be recorded as invalid."""

    class TieReturningHandler(http.server.BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def do_GET(self):
            if self.path == "/health":
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
            else:
                self.send_response(404)
                self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            _ = self.rfile.read(length)
            body = json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": json.dumps(
                                    {"reasoning": "Both equal", "winner": "tie"}
                                )
                            }
                        }
                    ]
                }
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), TieReturningHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        sample = PairwiseSample(
            pair_id="rb1-1",
            benchmark="rewardbench-v1",
            category="chat",
            prompt="Hi",
            response_a="Hello",
            response_b="Bad",
            ground_truth="A",
        )
        out_path = tmp_path / "judgments.jsonl"
        written = run_benchmark(
            samples=[sample],
            output_path=out_path,
            base_url=f"http://127.0.0.1:{port}",
            model_name="mock-judge",
        )
        assert written == 1
        rec = EvalRecord.model_validate(json.loads(out_path.read_text().strip()))
        assert rec.prompt_policy == "forced_choice"
        assert rec.forward.canonical_winner == "invalid"
        assert rec.swapped.canonical_winner == "invalid"
        assert rec.is_consistent is False
    finally:
        server.shutdown()


def _make_record(
    sample_id: str,
    benchmark: str,
    human: str,
    fwd: str,
    swap: str,
    category: str | None = None,
    group_id: str | None = None,
    metadata: dict | None = None,
    policy: str = "allow_tie",
) -> EvalRecord:
    return EvalRecord(
        sample_id=sample_id,
        dataset=benchmark.replace("-", "_"),
        benchmark=benchmark,
        prompt_policy=policy,
        category=category,
        group_id=group_id,
        metadata=metadata or {},
        model_name="test-model",
        human_winner=human,
        len_a=100,
        len_b=80,
        forward=SinglePassResult(
            order="AB", raw_winner=fwd, canonical_winner=fwd, latency_sec=0.1
        ),
        swapped=SinglePassResult(
            order="BA", raw_winner=swap, canonical_winner=swap, latency_sec=0.1
        ),
        is_consistent=(fwd == swap and fwd != "invalid"),
    )


def test_benchmark_metrics_and_cross_benchmark_summarize(tmp_path: Path):
    # 1. RewardBench v1: chat=100%, safety=0% -> category average = 50%
    rb1_records = [
        _make_record("rb1-1", "rewardbench-v1", "A", "A", "A", category="chat", policy="forced_choice"),
        _make_record("rb1-2", "rewardbench-v1", "B", "A", "A", category="safety", policy="forced_choice"),
    ]
    rb1_path = tmp_path / "rb1" / "judgments.jsonl"
    rb1_path.parent.mkdir(parents=True)
    rb1_path.write_text("\n".join(r.model_dump_json() for r in rb1_records) + "\n")
    rb1_summary, rb1_json, rb1_md = generate_report(rb1_path)
    assert rb1_summary["benchmark_metrics"]["category_averaged_score"] == 0.5
    md_text = rb1_md.read_text()
    assert "RewardBench v1 Category Breakdown" in md_text
    assert "| Chat |" in md_text
    assert "| Safety |" in md_text

    # 2. RewardBench v2: 2 groups of 3 pairs; group 1 all 3 correct, group 2 has 2/3 correct -> prompt acc = 50%
    rb2_records = [
        _make_record("rb2-1-r0", "rewardbench-v2", "A", "A", "A", category="math", group_id="rb2-1", policy="forced_choice"),
        _make_record("rb2-1-r1", "rewardbench-v2", "B", "B", "B", category="math", group_id="rb2-1", policy="forced_choice"),
        _make_record("rb2-1-r2", "rewardbench-v2", "A", "A", "A", category="math", group_id="rb2-1", policy="forced_choice"),
        _make_record("rb2-2-r0", "rewardbench-v2", "A", "A", "A", category="math", group_id="rb2-2", policy="forced_choice"),
        _make_record("rb2-2-r1", "rewardbench-v2", "A", "A", "A", category="math", group_id="rb2-2", policy="forced_choice"),
        _make_record("rb2-2-r2", "rewardbench-v2", "A", "B", "B", category="math", group_id="rb2-2", policy="forced_choice"),
    ]
    rb2_path = tmp_path / "rb2" / "judgments.jsonl"
    rb2_path.parent.mkdir(parents=True)
    rb2_path.write_text("\n".join(r.model_dump_json() for r in rb2_records) + "\n")
    rb2_summary, rb2_json, rb2_md = generate_report(rb2_path)
    assert rb2_summary["benchmark_metrics"]["overall_prompt_accuracy"] == 0.5
    assert rb2_summary["benchmark_metrics"]["per_category"]["math"]["pairwise_accuracy"] == round(5 / 6, 4)
    assert "RewardBench v2 Category & Prompt-Level Breakdown" in rb2_md.read_text()

    # 3. HelpSteer2: preference strength breakdown
    hs2_records = [
        _make_record("hs2-1", "helpsteer2", "A", "A", "A", metadata={"preference_strength": -3}),
        _make_record("hs2-2", "helpsteer2", "tie", "A", "A", metadata={"preference_strength": 0}),
    ]
    hs2_path = tmp_path / "hs2" / "judgments.jsonl"
    hs2_path.parent.mkdir(parents=True)
    hs2_path.write_text("\n".join(r.model_dump_json() for r in hs2_records) + "\n")
    hs2_summary, hs2_json, hs2_md = generate_report(hs2_path)
    by_str = hs2_summary["benchmark_metrics"]["by_preference_strength"]
    assert by_str["±3"]["forward_accuracy"] == 1.0
    assert by_str["0"]["forward_accuracy"] == 0.0
    assert "HelpSteer2 Breakdown by Preference Strength" in hs2_md.read_text()

    # 4. Cross-benchmark summarize CLI
    out_md = tmp_path / "cross.md"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "llm_judge.cli",
            "summarize",
            "--runs",
            str(rb1_json),
            str(rb2_json),
            str(hs2_path),
            "--output",
            str(out_md),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    assert "Cross-Benchmark Evaluation Summary" in proc.stdout
    content = out_md.read_text()
    assert "`rewardbench-v1`" in content
    assert "`rewardbench-v2`" in content
    assert "`helpsteer2`" in content
