from pathlib import Path
from typing import Any, Iterable

from llm_judge.datasets.common import save_samples, stratified_sample
from llm_judge.schemas import PairwiseSample, WinnerLabel


def load_dataset(*args: Any, **kwargs: Any) -> Any:
    """Lazy wrapper around HuggingFace datasets.load_dataset."""
    from datasets import load_dataset as _hf_load_dataset

    return _hf_load_dataset(*args, **kwargs)


def _map_preference_strength(strength: int) -> WinnerLabel:
    if strength < 0:
        return "A"
    if strength > 0:
        return "B"
    return "tie"


def build_helpsteer2_samples(
    rows: Iterable[dict[str, Any]],
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Normalize HelpSteer2-Preference rows into unified pairwise samples."""
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")

    samples: list[PairwiseSample] = []
    for idx, row in enumerate(rows):
        prompt = str(row.get("prompt", "")).strip()
        resp_a = str(row.get("response_1", row.get("response_a", ""))).strip()
        resp_b = str(row.get("response_2", row.get("response_b", ""))).strip()
        raw_strength = row.get("preference_strength")
        if not prompt or not resp_a or not resp_b or raw_strength is None:
            continue

        try:
            strength = int(raw_strength)
        except (TypeError, ValueError):
            continue
        if strength < -3 or strength > 3:
            continue

        winner = _map_preference_strength(strength)
        row_id = str(row.get("id", idx))
        pair_id = f"hs2-{row_id}"
        abs_strength = abs(strength)
        category = f"strength_{abs_strength}"

        samples.append(
            PairwiseSample(
                sample_id=pair_id,
                pair_id=pair_id,
                benchmark="helpsteer2",
                dataset="helpsteer2",
                category=category,
                metadata={
                    "preference_strength": strength,
                    "abs_preference_strength": abs_strength,
                },
                prompt=prompt,
                response_a=resp_a,
                response_b=resp_b,
                human_winner=winner,
                ground_truth=winner,
            )
        )

    samples.sort(key=lambda s: s.sample_id)
    return stratified_sample(samples, limit=limit, seed=seed, group_by_group_id=False)


def prepare_helpsteer2(
    output_path: Path,
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Download HelpSteer2-Preference and save a deterministic dataset file."""
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")
    ds = load_dataset("nvidia/HelpSteer2", data_dir="preference", split="train")
    selected = build_helpsteer2_samples(ds, limit=limit, seed=seed)
    save_samples(selected, output_path)
    return selected
