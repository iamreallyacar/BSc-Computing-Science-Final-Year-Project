import argparse
import sys
from pathlib import Path

from llm_judge.client import ServerUnreachableError
from llm_judge.dashboard_server import serve_dashboard
from llm_judge.datasets import default_output_path, load_samples, prepare_benchmark
from llm_judge.judge import run_benchmark
from llm_judge.report import (
    InvalidJudgmentsError,
    format_markdown_report,
    generate_report,
    summarize_runs,
)
from llm_judge.schemas import SUPPORTED_BENCHMARKS

DEFAULT_DATA_PATH = Path("data/mt_bench_sample.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="llm-judge",
        description="Scientific evaluation pipeline for local LLM-as-a-Judge experiments.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prep = sub.add_parser("prepare", help="Download and prepare a benchmark dataset.")
    p_prep.add_argument(
        "--benchmark",
        choices=SUPPORTED_BENCHMARKS,
        default="mt-bench",
        help="Benchmark to prepare (default: mt-bench).",
    )
    p_prep.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of pairs to include (default: all valid pairs).",
    )
    p_prep.add_argument("--seed", type=int, default=42, help="Random seed for sampling.")
    p_prep.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output JSONL path (defaults to data/<benchmark>_sample.jsonl).",
    )

    p_run = sub.add_parser("run", help="Run pairwise judging against a local llama-server.")
    p_run.add_argument("--name", required=True, help="Run/model label (e.g. gemma4-e4b).")
    p_run.add_argument(
        "--base-url", default="http://127.0.0.1:8080", help="llama-server base URL."
    )
    p_run.add_argument(
        "--data", type=Path, default=DEFAULT_DATA_PATH, help="Prepared dataset JSONL."
    )
    p_run.add_argument("--temperature", type=float, default=0.0, help="Sampling temperature.")
    p_run.add_argument("--seed", type=int, default=42, help="Sampling seed for reproducibility.")
    p_run.add_argument(
        "--results-dir", type=Path, default=Path("results"), help="Base results directory."
    )

    p_eval = sub.add_parser("evaluate", help="Compute metrics and generate summary report.")
    p_eval.add_argument(
        "--run", type=Path, required=True, help="Path to judgments.jsonl from a run."
    )

    p_sum = sub.add_parser(
        "summarize", help="Aggregate multiple evaluated runs into a cross-benchmark report."
    )
    p_sum.add_argument(
        "--runs",
        type=Path,
        nargs="+",
        required=True,
        help="Paths to judgments.jsonl or summary.json files.",
    )
    p_sum.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional output Markdown path for the cross-benchmark summary.",
    )

    p_dash = sub.add_parser(
        "dashboard", help="Start the local read-only interactive web dashboard."
    )
    p_dash.add_argument(
        "--results-dir",
        type=Path,
        default=Path("results"),
        help="Directory containing evaluated run folders (default: results/).",
    )
    p_dash.add_argument(
        "--data-dir",
        type=Path,
        default=Path("data"),
        help="Optional directory containing prepared dataset JSONL files for prompt/response text (default: data/).",
    )
    p_dash.add_argument(
        "--host",
        default="127.0.0.1",
        help="Local host to bind (default: 127.0.0.1).",
    )
    p_dash.add_argument(
        "--port",
        type=int,
        default=8501,
        help="Local port to bind (default: 8501).",
    )

    args = parser.parse_args()

    if args.command == "prepare":
        output_path = args.output or default_output_path(args.benchmark)
        samples = prepare_benchmark(
            benchmark=args.benchmark,
            output_path=output_path,
            limit=args.limit,
            seed=args.seed,
        )
        print(f"Saved {len(samples)} {args.benchmark} samples to {output_path}")
    elif args.command == "run":
        samples = load_samples(args.data)
        out_path = args.results_dir / args.name / "judgments.jsonl"
        try:
            run_benchmark(
                samples=samples,
                output_path=out_path,
                base_url=args.base_url,
                model_name=args.name,
                temperature=args.temperature,
                seed=args.seed,
            )
        except ServerUnreachableError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
    elif args.command == "evaluate":
        try:
            summary, json_path, md_path = generate_report(args.run)
        except InvalidJudgmentsError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        print(format_markdown_report(summary))
        print(f"Saved {json_path} and {md_path}")
    elif args.command == "summarize":
        try:
            _, markdown = summarize_runs(args.runs, output_path=args.output)
        except InvalidJudgmentsError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        print(markdown)
        if args.output is not None:
            print(f"Saved cross-benchmark summary to {args.output}")
    elif args.command == "dashboard":
        try:
            serve_dashboard(
                results_dir=args.results_dir,
                host=args.host,
                port=args.port,
                data_dir=args.data_dir,
            )
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
