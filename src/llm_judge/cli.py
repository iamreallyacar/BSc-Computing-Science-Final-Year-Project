import argparse
import sys
from pathlib import Path

from llm_judge.client import ServerUnreachableError
from llm_judge.datasets.mt_bench import load_samples, prepare_mt_bench
from llm_judge.judge import run_benchmark
from llm_judge.report import InvalidJudgmentsError, format_markdown_report, generate_report

DEFAULT_DATA_PATH = Path("data/mt_bench_sample.jsonl")


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="llm-judge",
        description="Scientific evaluation pipeline for local LLM-as-a-Judge experiments.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_prep = sub.add_parser("prepare", help="Download and prepare MT-Bench human judgments.")
    p_prep.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional maximum number of pairs to include (default: all valid pairs).",
    )
    p_prep.add_argument("--seed", type=int, default=42, help="Random seed for sampling.")
    p_prep.add_argument(
        "--output", type=Path, default=DEFAULT_DATA_PATH, help="Output JSONL path."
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

    args = parser.parse_args()

    if args.command == "prepare":
        samples = prepare_mt_bench(args.output, limit=args.limit, seed=args.seed)
        print(f"Saved {len(samples)} MT-Bench samples to {args.output}")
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


if __name__ == "__main__":
    main()
