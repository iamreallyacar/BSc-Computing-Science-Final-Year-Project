import random
from pathlib import Path
from typing import Any, Iterable

from llm_judge.datasets.common import save_samples, stratified_sample
from llm_judge.schemas import PairwiseSample, WinnerLabel


def load_dataset(*args: Any, **kwargs: Any) -> Any:
    """Lazy wrapper around HuggingFace datasets.load_dataset."""
    from datasets import load_dataset as _hf_load_dataset

    return _hf_load_dataset(*args, **kwargs)


def _extract_chosen(raw_chosen: Any) -> str:
    if isinstance(raw_chosen, list):
        return str(raw_chosen[0]).strip() if raw_chosen else ""
    return str(raw_chosen or "").strip()


def _extract_rejected_list(raw_rejected: Any) -> list[str]:
    if isinstance(raw_rejected, list):
        return [str(x).strip() for x in raw_rejected if str(x).strip()]
    if raw_rejected is None:
        return []
    val = str(raw_rejected).strip()
    return [val] if val else []


def build_rewardbench_v2_samples(
    rows: Iterable[dict[str, Any]],
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Expand RewardBench v2 1-chosen/3-rejected prompts into grouped pairwise comparisons."""
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")

    normalized: list[tuple[str, dict[str, Any]]] = []
    for idx, row in enumerate(rows):
        prompt = str(row.get("prompt", "")).strip()
        chosen = _extract_chosen(row.get("chosen"))
        rejected_list = _extract_rejected_list(row.get("rejected"))
        if not prompt or not chosen or len(rejected_list) != 3:
            continue

        row_id = str(row.get("id", idx))
        subset = str(row.get("subset", row.get("category", ""))).strip()
        category = subset.lower().replace(" ", "-") if subset else "uncategorized"
        normalized.append(
            (
                row_id,
                {
                    "row_id": row_id,
                    "prompt": prompt,
                    "chosen": chosen,
                    "rejected_list": rejected_list,
                    "subset": subset,
                    "category": category,
                },
            )
        )

    normalized.sort(key=lambda item: item[0])
    rng = random.Random(seed)
    samples: list[PairwiseSample] = []

    for row_id, item in normalized:
        group_id = f"rb2-{row_id}"
        for rej_idx, rejected in enumerate(item["rejected_list"]):
            swap = rng.random() < 0.5
            if swap:
                resp_a, resp_b = rejected, item["chosen"]
                winner: WinnerLabel = "B"
            else:
                resp_a, resp_b = item["chosen"], rejected
                winner = "A"

            pair_id = f"{group_id}-r{rej_idx}"
            samples.append(
                PairwiseSample(
                    sample_id=pair_id,
                    pair_id=pair_id,
                    benchmark="rewardbench-v2",
                    dataset="rewardbench_v2",
                    group_id=group_id,
                    category=item["category"],
                    metadata={
                        "subset": item["subset"],
                        "rejected_index": rej_idx,
                        "group_size": len(item["rejected_list"]),
                    },
                    prompt=item["prompt"],
                    response_a=resp_a,
                    response_b=resp_b,
                    human_winner=winner,
                    ground_truth=winner,
                )
            )

    return stratified_sample(samples, limit=limit, seed=seed, group_by_group_id=True)


def prepare_rewardbench_v2(
    output_path: Path,
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Download RewardBench v2 (allenai/reward-bench-2) and save a deterministic dataset file."""
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")
    ds = load_dataset("allenai/reward-bench-2", split="test")
    selected = build_rewardbench_v2_samples(ds, limit=limit, seed=seed)
    save_samples(selected, output_path)
    return selected
