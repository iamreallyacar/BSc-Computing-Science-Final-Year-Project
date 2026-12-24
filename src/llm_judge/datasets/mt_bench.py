from collections import Counter
import json
import random
from pathlib import Path
from typing import Any, Iterable

from datasets import load_dataset

from llm_judge.schemas import PairwiseSample, WinnerLabel

WINNER_MAP: dict[str, WinnerLabel] = {
    "model_a": "A",
    "model_b": "B",
    "tie": "tie",
    "tie (bothbad)": "tie",
}


def _invert_winner(label: WinnerLabel) -> WinnerLabel:
    if label == "A":
        return "B"
    if label == "B":
        return "A"
    return "tie"


def _extract_turn(
    conversation: list[dict[str, Any]],
    turn: int,
) -> tuple[str | None, str | None, str, str] | None:
    """Extract (prior_prompt, prior_response, prompt, response) for Turn 1 or Turn 2."""
    if turn == 1:
        if len(conversation) < 2:
            return None
        prompt = str(conversation[0].get("content", "")).strip()
        response = str(conversation[1].get("content", "")).strip()
        if not prompt or not response:
            return None
        return None, None, prompt, response

    if turn == 2:
        if len(conversation) < 4:
            return None
        prior_prompt = str(conversation[0].get("content", "")).strip()
        prior_response = str(conversation[1].get("content", "")).strip()
        prompt = str(conversation[2].get("content", "")).strip()
        response = str(conversation[3].get("content", "")).strip()
        if not prior_prompt or not prior_response or not prompt or not response:
            return None
        return prior_prompt, prior_response, prompt, response

    return None


def _majority_vote(votes: list[WinnerLabel]) -> WinnerLabel | None:
    """Return the strict majority winner (>50% of votes), or None if no clear majority."""
    if not votes:
        return None
    counts = Counter(votes)
    top_label, top_count = counts.most_common(1)[0]
    if top_count * 2 > len(votes):
        return top_label
    return None


def build_mt_bench_samples(
    rows: Iterable[dict[str, Any]],
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Aggregate MT-Bench human judgment rows into deduplicated majority-vote pairs."""
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")

    grouped_votes: dict[tuple[int, int, str, str], list[WinnerLabel]] = {}
    grouped_payload: dict[tuple[int, int, str, str], dict[str, Any]] = {}

    for row in rows:
        raw_turn = row.get("turn")
        if raw_turn not in (1, 2):
            continue
        turn = int(raw_turn)

        raw_winner = str(row.get("winner", "")).strip().lower()
        winner = WINNER_MAP.get(raw_winner)
        if winner is None:
            continue

        model_a = str(row.get("model_a", "")).strip()
        model_b = str(row.get("model_b", "")).strip()
        if not model_a or not model_b:
            continue

        conv_a = row.get("conversation_a") or []
        conv_b = row.get("conversation_b") or []
        ext_a = _extract_turn(conv_a, turn)
        ext_b = _extract_turn(conv_b, turn)
        if ext_a is None or ext_b is None:
            continue

        prior_prompt_a, prior_resp_a, prompt_a, resp_a = ext_a
        _, prior_resp_b, _, resp_b = ext_b
        question_id = int(row["question_id"])

        # Canonicalize model ordering so reversed annotations aggregate into the same pair.
        if model_a <= model_b:
            pair_key = (question_id, turn, model_a, model_b)
            canonical_winner = winner
            payload = {
                "question_id": question_id,
                "turn": turn,
                "prior_prompt": prior_prompt_a,
                "prior_response_a": prior_resp_a,
                "prior_response_b": prior_resp_b,
                "prompt": prompt_a,
                "response_a": resp_a,
                "response_b": resp_b,
                "model_a": model_a,
                "model_b": model_b,
            }
        else:
            pair_key = (question_id, turn, model_b, model_a)
            canonical_winner = _invert_winner(winner)
            payload = {
                "question_id": question_id,
                "turn": turn,
                "prior_prompt": prior_prompt_a,
                "prior_response_a": prior_resp_b,
                "prior_response_b": prior_resp_a,
                "prompt": prompt_a,
                "response_a": resp_b,
                "response_b": resp_a,
                "model_a": model_b,
                "model_b": model_a,
            }

        grouped_votes.setdefault(pair_key, []).append(canonical_winner)
        grouped_payload.setdefault(pair_key, payload)

    samples: list[PairwiseSample] = []
    for pair_key in sorted(grouped_votes):
        majority = _majority_vote(grouped_votes[pair_key])
        if majority is None:
            continue
        p = grouped_payload[pair_key]
        sample_id = f"mtbench-q{p['question_id']}-t{p['turn']}-{p['model_a']}-vs-{p['model_b']}"
        samples.append(
            PairwiseSample(
                sample_id=sample_id,
                question_id=p["question_id"],
                turn=p["turn"],
                prior_prompt=p["prior_prompt"],
                prior_response_a=p["prior_response_a"],
                prior_response_b=p["prior_response_b"],
                prompt=p["prompt"],
                response_a=p["response_a"],
                response_b=p["response_b"],
                model_a=p["model_a"],
                model_b=p["model_b"],
                human_winner=majority,
            )
        )

    rng = random.Random(seed)
    rng.shuffle(samples)

    if limit is not None:
        samples = samples[:limit]

    return samples


def prepare_mt_bench(
    output_path: Path,
    limit: int | None = None,
    seed: int = 42,
) -> list[PairwiseSample]:
    """Download MT-Bench human judgments and save a deterministic dataset file."""
    ds = load_dataset("lmsys/mt_bench_human_judgments", split="human")
    selected = build_mt_bench_samples(ds, limit=limit, seed=seed)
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
