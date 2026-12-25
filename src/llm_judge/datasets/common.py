from collections import defaultdict
import json
import os
import random
import tempfile
from pathlib import Path
from typing import Iterable

from pydantic import ValidationError

from llm_judge.schemas import PairwiseSample


class DatasetLoadError(ValueError):
    """Raised when a prepared dataset JSONL file is missing, unreadable, or invalid."""


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically write UTF-8 text to path via temp file + fsync + os.replace."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def save_samples(samples: Iterable[PairwiseSample], path: Path) -> None:
    lines = [sample.model_dump_json() for sample in samples]
    content = ("\n".join(lines) + "\n") if lines else ""
    atomic_write_text(path, content)


def load_samples(path: Path) -> list[PairwiseSample]:
    if not path.exists():
        raise DatasetLoadError(f"Dataset file not found: {path}")
    if not path.is_file():
        raise DatasetLoadError(f"Dataset path is not a file: {path}")

    samples: list[PairwiseSample] = []
    try:
        with path.open("r", encoding="utf-8") as f:
            for lineno, raw_line in enumerate(f, start=1):
                line = raw_line.strip()
                if not line:
                    continue
                try:
                    data = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise DatasetLoadError(
                        f"Corrupted dataset file {path} at line {lineno}: invalid JSON ({exc.msg})."
                    ) from exc
                try:
                    samples.append(PairwiseSample.model_validate(data))
                except ValidationError as exc:
                    first_err = exc.errors()[0]
                    loc = ".".join(str(p) for p in first_err["loc"])
                    raise DatasetLoadError(
                        f"Invalid sample in {path} at line {lineno} ({loc}): {first_err['msg']}."
                    ) from exc
    except (OSError, UnicodeError) as exc:
        raise DatasetLoadError(f"Could not read dataset file {path}: {exc}") from exc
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
    if not selected:
        min_group = min(len(grp) for grps in ordered_groups.values() for grp in grps)
        raise ValueError(
            f"limit ({limit}) is smaller than the minimum prompt group size ({min_group}); "
            f"use --limit >= {min_group} to keep prompt groups intact."
        )
    return selected
