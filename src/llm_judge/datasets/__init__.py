from pathlib import Path

from llm_judge.datasets.common import (
    DatasetLoadError,
    atomic_write_text,
    load_samples,
    save_samples,
    stratified_sample,
)
from llm_judge.datasets.helpsteer2 import build_helpsteer2_samples, prepare_helpsteer2
from llm_judge.datasets.mt_bench import build_mt_bench_samples, prepare_mt_bench
from llm_judge.datasets.rewardbench_v1 import (
    build_rewardbench_v1_samples,
    prepare_rewardbench_v1,
)
from llm_judge.datasets.rewardbench_v2 import (
    build_rewardbench_v2_samples,
    prepare_rewardbench_v2,
)
from llm_judge.schemas import BenchmarkName, PairwiseSample


def default_output_path(benchmark: BenchmarkName) -> Path:
    return Path("data") / f"{benchmark.replace('-', '_')}_sample.jsonl"


def prepare_benchmark(
    benchmark: BenchmarkName,
    output_path: Path,
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    if benchmark == "mt-bench":
        return prepare_mt_bench(output_path, limit=limit, seed=seed)
    if benchmark == "rewardbench-v1":
        return prepare_rewardbench_v1(output_path, limit=limit, seed=seed)
    if benchmark == "rewardbench-v2":
        return prepare_rewardbench_v2(output_path, limit=limit, seed=seed)
    if benchmark == "helpsteer2":
        return prepare_helpsteer2(output_path, limit=limit, seed=seed)
    raise ValueError(f"Unsupported benchmark: {benchmark}")


__all__ = [
    "build_helpsteer2_samples",
    "build_mt_bench_samples",
    "build_rewardbench_v1_samples",
    "build_rewardbench_v2_samples",
    "default_output_path",
    "load_samples",
    "prepare_benchmark",
    "prepare_helpsteer2",
    "prepare_mt_bench",
    "prepare_rewardbench_v1",
    "prepare_rewardbench_v2",
    "save_samples",
    "stratified_sample",
]
