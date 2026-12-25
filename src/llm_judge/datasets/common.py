from collections import defaultdict
import json
import random
from pathlib import Path
from typing import Iterable

from llm_judge.schemas import PairwiseSample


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


def stratified_sample(
    samples: list[PairwiseSample],
    limit: int | None = None,
    seed: int = 42,
    group_by_group_id: bool = False,
) -> list[PairwiseSample]:
    """Deterministically subsample pairs stratified across categories.

    When group_by_group_id=True (e.g. RewardBench v2), all pairs sharing a
    group_id are kept together as an atomic unit and never split.
    """
    if limit is not None and limit <= 0:
        raise ValueError("limit must be a positive integer when provided.")
    if not samples:
        return []

    rng = random.Random(seed)

    if not group_by_group_id:
        by_cat: dict[str, list[PairwiseSample]] = defaultdict(list)
        for s in samples:
            by_cat[s.category or "uncategorized"].append(s)

        categories = sorted(by_cat)
        for cat in categories:
            rng.shuffle(by_cat[cat])

        if limit is None:
            result: list[PairwiseSample] = []
            for cat in categories:
                result.extend(by_cat[cat])
            return result

        selected: list[PairwiseSample] = []
        indices = {cat: 0 for cat in categories}
        while len(selected) < limit:
            progressed = False
            for cat in categories:
                if len(selected) >= limit:
                    break
                idx = indices[cat]
                if idx < len(by_cat[cat]):
                    selected.append(by_cat[cat][idx])
                    indices[cat] = idx + 1
                    progressed = True
            if not progressed:
                break
        return selected

    # Grouped stratified sampling (keeps group_id prompts intact)
    groups_by_cat: dict[str, dict[str, list[PairwiseSample]]] = defaultdict(
        lambda: defaultdict(list)
    )
    for s in samples:
        cat = s.category or "uncategorized"
        gid = s.group_id or s.sample_id
        groups_by_cat[cat][gid].append(s)

    categories = sorted(groups_by_cat)
    ordered_groups: dict[str, list[list[PairwiseSample]]] = {}
    for cat in categories:
        group_list = [groups_by_cat[cat][gid] for gid in sorted(groups_by_cat[cat])]
        rng.shuffle(group_list)
        ordered_groups[cat] = group_list

    if limit is None:
        result = []
        for cat in categories:
            for grp in ordered_groups[cat]:
                result.extend(grp)
        return result

    selected = []
    indices = {cat: 0 for cat in categories}
    while len(selected) < limit:
        progressed = False
        for cat in categories:
            idx = indices[cat]
            if idx < len(ordered_groups[cat]):
                grp = ordered_groups[cat][idx]
                if len(selected) + len(grp) <= limit:
                    selected.extend(grp)
                    indices[cat] = idx + 1
                    progressed = True
        if not progressed:
            break
    return selected
