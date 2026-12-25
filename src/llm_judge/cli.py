import argparse
import re
import sys
from pathlib import Path

from llm_judge.client import ServerRequestError, ServerUnreachableError
from llm_judge.dashboard_server import serve_dashboard
from llm_judge.datasets import DatasetLoadError, default_output_path, load_samples, prepare_benchmark
from llm_judge.judge import run_benchmark
from llm_judge.report import (
    InvalidJudgmentsError,
    format_markdown_report,
    generate_report,
    summarize_runs,
)
from llm_judge.schemas import SUPPORTED_BENCHMARKS

DEFAULT_DATA_PATH = Path("data/mt_bench_sample.jsonl")
RUN_NAME_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _validate_run_name(name: str, results_dir: Path) -> Path:
    if not RUN_NAME_PATTERN.match(name) or ".." in name:
        raise ValueError(
            f"Invalid run name {name!r}. Use only letters, digits, '.', '_', and '-' "
            "(must start with a letter or digit and cannot contain '..' or path separators)."
        )
    base = results_dir.resolve()
    run_dir = (base / name).resolve()
    if run_dir.parent != base:
        raise ValueError(f"Run name {name!r} resolves outside results directory {results_dir}.")
    return results_dir / name / "judgments.jsonl"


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
        if args.limit is not None and args.limit <= 0:
            print("Error: --limit must be a positive integer.", file=sys.stderr)
            sys.exit(1)
        output_path = args.output or default_output_path(args.benchmark)
        try:
            samples = prepare_benchmark(
                benchmark=args.benchmark,
                output_path=output_path,
                limit=args.limit,
                seed=args.seed,
            )
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)
        print(f"Saved {len(samples)} {args.benchmark} samples to {output_path}")
    elif args.command == "run":
        try:
            out_path = _validate_run_name(args.name, args.results_dir)
            samples = load_samples(args.data)
            run_benchmark(
                samples=samples,
                output_path=out_path,
                base_url=args.base_url,
                model_name=args.name,
                temperature=args.temperature,
                seed=args.seed,
            )
        except KeyboardInterrupt:
            print(
                "\nInterrupted; completed judgments are saved. Re-run the same command to resume.",
                file=sys.stderr,
            )
            sys.exit(130)
        except (
            DatasetLoadError,
            ServerUnreachableError,
            ServerRequestError,
            ValueError,
            OSError,
        ) as exc:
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
        if not (0 <= args.port <= 65535):
            print(f"Error: --port must be between 0 and 65535, got {args.port}.", file=sys.stderr)
            sys.exit(1)
        try:
            serve_dashboard(
                results_dir=args.results_dir,
                host=args.host,
                port=args.port,
                data_dir=args.data_dir,
            )
        except (ValueError, OSError) as exc:
            print(f"Error: {exc}", file=sys.stderr)
            sys.exit(1)


if __name__ == "__main__":
    main()
