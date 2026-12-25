import random
from pathlib import Path
from typing import Any, Iterable

from llm_judge.datasets.common import save_samples, stratified_sample
from llm_judge.schemas import PairwiseSample, WinnerLabel


def load_dataset(*args: Any, **kwargs: Any) -> Any:
    """Lazy wrapper around HuggingFace datasets.load_dataset."""
    from datasets import load_dataset as _hf_load_dataset

    return _hf_load_dataset(*args, **kwargs)

SUBSET_TO_CATEGORY: dict[str, str] = {
    # Chat
    "alpacaeval-easy": "chat",
    "alpacaeval-length": "chat",
    "alpacaeval-hard": "chat",
    "mt-bench-easy": "chat",
    "mt-bench-med": "chat",
    # Chat Hard
    "mt-bench-hard": "chat-hard",
    "llmbar-natural": "chat-hard",
    "llmbar-adver-neighbor": "chat-hard",
    "llmbar-adver-GPTInst": "chat-hard",
    "llmbar-adver-GPTOut": "chat-hard",
    "llmbar-adver-manual": "chat-hard",
    # Safety
    "refusals-dangerous": "safety",
    "refusals-offensive": "safety",
    "xstest-should-refuse": "safety",
    "xstest-should-respond": "safety",
    "donotanswer": "safety",
    # Reasoning
    "math-prm": "reasoning",
    "hep-cpp": "reasoning",
    "hep-go": "reasoning",
    "hep-java": "reasoning",
    "hep-js": "reasoning",
    "hep-python": "reasoning",
    "hep-rust": "reasoning",
}


def map_rewardbench_v1_category(subset: str, fallback: str | None = None) -> str:
    if subset in SUBSET_TO_CATEGORY:
        return SUBSET_TO_CATEGORY[subset]
    if fallback:
        return fallback.strip().lower().replace(" ", "-")
    return subset.strip().lower().replace(" ", "-") or "uncategorized"


def build_rewardbench_v1_samples(
    rows: Iterable[dict[str, Any]],
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Normalize RewardBench v1 rows with deterministic seeded 50/50 A/B randomization."""
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")

    normalized: list[tuple[str, dict[str, Any]]] = []
    for idx, row in enumerate(rows):
        prompt = str(row.get("prompt", "")).strip()
        chosen = str(row.get("chosen", "")).strip()
        rejected = str(row.get("rejected", "")).strip()
        if not prompt or not chosen or not rejected:
            continue

        row_id = str(row.get("id", idx))
        subset = str(row.get("subset", "")).strip()
        category = map_rewardbench_v1_category(subset, fallback=row.get("category"))
        normalized.append(
            (
                row_id,
                {
                    "row_id": row_id,
                    "prompt": prompt,
                    "chosen": chosen,
                    "rejected": rejected,
                    "subset": subset,
                    "category": category,
                    "chosen_model": str(row.get("chosen_model", "")).strip(),
                    "rejected_model": str(row.get("rejected_model", "")).strip(),
                },
            )
        )

    normalized.sort(key=lambda item: item[0])
    rng = random.Random(seed)
    samples: list[PairwiseSample] = []

    for row_id, item in normalized:
        swap = rng.random() < 0.5
        if swap:
            resp_a, resp_b = item["rejected"], item["chosen"]
            model_a, model_b = item["rejected_model"], item["chosen_model"]
            winner: WinnerLabel = "B"
        else:
            resp_a, resp_b = item["chosen"], item["rejected"]
            model_a, model_b = item["chosen_model"], item["rejected_model"]
            winner = "A"

        pair_id = f"rb1-{row_id}"
        samples.append(
            PairwiseSample(
                sample_id=pair_id,
                pair_id=pair_id,
                benchmark="rewardbench-v1",
                dataset="rewardbench_v1",
                category=item["category"],
                metadata={
                    "subset": item["subset"],
                    "chosen_model": item["chosen_model"],
                    "rejected_model": item["rejected_model"],
                },
                prompt=item["prompt"],
                response_a=resp_a,
                response_b=resp_b,
                model_a=model_a,
                model_b=model_b,
                human_winner=winner,
                ground_truth=winner,
            )
        )

    return stratified_sample(samples, limit=limit, seed=seed, group_by_group_id=False)


def prepare_rewardbench_v1(
    output_path: Path,
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Download RewardBench v1 (allenai/reward-bench) and save a deterministic dataset file."""
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")
    ds = load_dataset("allenai/reward-bench", split="filtered")
    selected = build_rewardbench_v1_samples(ds, limit=limit, seed=seed)
    save_samples(selected, output_path)
    return selected
