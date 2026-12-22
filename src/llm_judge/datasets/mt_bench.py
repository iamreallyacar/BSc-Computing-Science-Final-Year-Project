import json
import random
from pathlib import Path
from typing import Iterable

from datasets import load_dataset

from llm_judge.schemas import PairwiseSample, WinnerLabel

WINNER_MAP: dict[str, WinnerLabel] = {
    "model_a": "A",
    "model_b": "B",
    "tie": "tie",
    "tie (bothbad)": "tie",
}


def _extract_turn1(conversation: list[dict[str, str]]) -> tuple[str, str] | None:
    if len(conversation) < 2:
        return None
    prompt = conversation[0].get("content", "").strip()
    response = conversation[1].get("content", "").strip()
    if not prompt or not response:
        return None
    return prompt, response


def prepare_mt_bench(
    output_path: Path,
    limit: int = 100,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Download MT-Bench human judgments and save a deterministic stratified sample."""
    ds = load_dataset("lmsys/mt_bench_human_judgments", split="human")

    buckets: dict[WinnerLabel, list[PairwiseSample]] = {"A": [], "B": [], "tie": []}
    seen_pairs: set[tuple[int, str, str]] = set()

    for idx, row in enumerate(ds):
        if row.get("turn") != 1:
            continue

        raw_winner = str(row.get("winner", "")).strip().lower()
        winner = WINNER_MAP.get(raw_winner)
        if winner is None:
            continue

        pair_key = (int(row["question_id"]), str(row["model_a"]), str(row["model_b"]))
        if pair_key in seen_pairs:
            continue

        turn_a = _extract_turn1(row.get("conversation_a") or [])
        turn_b = _extract_turn1(row.get("conversation_b") or [])
        if turn_a is None or turn_b is None:
            continue

        prompt_a, resp_a = turn_a
        _, resp_b = turn_b
        seen_pairs.add(pair_key)

        buckets[winner].append(
            PairwiseSample(
                sample_id=f"mtbench-{row['question_id']}-{idx}",
                question_id=int(row["question_id"]),
                prompt=prompt_a,
                response_a=resp_a,
                response_b=resp_b,
                model_a=str(row["model_a"]),
                model_b=str(row["model_b"]),
                human_winner=winner,
            )
        )

    rng = random.Random(seed)
    for items in buckets.values():
        rng.shuffle(items)

    # Stratified sampling across A, B, and tie
    per_class = limit // 3
    remainder = limit % 3
    selected: list[PairwiseSample] = []
    for i, label in enumerate(("A", "B", "tie")):
        take = per_class + (1 if i < remainder else 0)
        selected.extend(buckets[label][:take])

    rng.shuffle(selected)
    save_samples(selected, output_path)
    return selected


def save_samples(samples: Iterable[PairwiseSample], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for sample in samples:
            f.write(sample.model_dump_json() + "\n")


def load_samples(path: Path) -> list[PairwiseSample]:
    samples: list[PairwiseSample] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                samples.append(PairwiseSample.model_validate(json.loads(line)))
    return samples
