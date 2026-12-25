from collections import Counter, defaultdict
from typing import Any

from llm_judge.schemas import EvalRecord, WinnerLabel

LABELS: tuple[WinnerLabel, ...] = ("A", "B", "tie")

RB1_CATEGORY_ORDER: tuple[str, ...] = ("chat", "chat-hard", "safety", "reasoning")
HS2_STRENGTH_ORDER: tuple[int, ...] = (3, 2, 1, 0)


def cohens_kappa(y_true: list[str], y_pred: list[str]) -> float:
    """Compute Cohen's kappa for nominal labels without external ML dependencies."""
    n = len(y_true)
    if n == 0:
        return 0.0

    observed = sum(1 for a, b in zip(y_true, y_pred) if a == b) / n
    true_counts = Counter(y_true)
    pred_counts = Counter(y_pred)
    expected = sum((true_counts[lbl] / n) * (pred_counts[lbl] / n) for lbl in LABELS)

    if expected >= 1.0:
        return 1.0 if observed == 1.0 else 0.0
    return (observed - expected) / (1.0 - expected)


def confusion_matrix(y_true: list[str], y_pred: list[str]) -> dict[str, dict[str, int]]:
    matrix: dict[str, dict[str, int]] = {
        t: {p: 0 for p in LABELS} for t in LABELS
    }
    for t, p in zip(y_true, y_pred):
        if t in matrix and p in matrix[t]:
            matrix[t][p] += 1
    return matrix


def _compute_slice_stats(records: list[EvalRecord]) -> dict[str, Any]:
    n = len(records)
    if n == 0:
        return {
            "count": 0,
            "forward_accuracy": 0.0,
            "swapped_accuracy": 0.0,
            "consistency_rate": 0.0,
        }
    fwd_acc = sum(1 for r in records if r.human_winner == r.forward.canonical_winner) / n
    swap_acc = sum(1 for r in records if r.human_winner == r.swapped.canonical_winner) / n
    cons_rate = sum(1 for r in records if r.is_consistent) / n
    return {
        "count": n,
        "forward_accuracy": round(fwd_acc, 4),
        "swapped_accuracy": round(swap_acc, 4),
        "consistency_rate": round(cons_rate, 4),
    }


def _compute_benchmark_metrics(records: list[EvalRecord]) -> dict[str, Any]:
    benchmark = records[0].benchmark.strip().lower().replace("_", "-")

    if benchmark == "rewardbench-v1":
        by_cat: dict[str, list[EvalRecord]] = defaultdict(list)
        for r in records:
            by_cat[r.category or "uncategorized"].append(r)

        ordered_cats = [c for c in RB1_CATEGORY_ORDER if c in by_cat] + sorted(
            c for c in by_cat if c not in RB1_CATEGORY_ORDER
        )
        per_category = {cat: _compute_slice_stats(by_cat[cat]) for cat in ordered_cats}
        cat_avg = (
            sum(stats["forward_accuracy"] for stats in per_category.values())
            / len(per_category)
            if per_category
            else 0.0
        )
        return {
            "type": "rewardbench-v1",
            "per_category": per_category,
            "category_averaged_score": round(cat_avg, 4),
        }

    if benchmark == "rewardbench-v2":
        by_cat: dict[str, list[EvalRecord]] = defaultdict(list)
        for r in records:
            by_cat[r.category or "uncategorized"].append(r)

        # Group globally by non-empty group_id and count only complete 3-pair prompt groups.
        global_groups: dict[str, list[EvalRecord]] = defaultdict(list)
        incomplete_groups = 0
        for r in records:
            if not (r.group_id and r.group_id.strip()):
                incomplete_groups += 1
                continue
            global_groups[r.group_id].append(r)

        complete_groups_by_cat: dict[str, list[list[EvalRecord]]] = defaultdict(list)
        for grp in global_groups.values():
            cats = {r.category or "uncategorized" for r in grp}
            if len(grp) != 3 or len(cats) != 1:
                incomplete_groups += 1
                continue
            complete_groups_by_cat[next(iter(cats))].append(grp)

        per_category: dict[str, Any] = {}
        total_prompts = 0
        total_prompts_passed = 0

        for cat in sorted(by_cat):
            cat_records = by_cat[cat]
            pairwise_acc = (
                sum(1 for r in cat_records if r.human_winner == r.forward.canonical_winner)
                / len(cat_records)
            )
            cat_groups = complete_groups_by_cat.get(cat, [])
            prompts_passed = sum(
                1
                for grp in cat_groups
                if all(r.human_winner == r.forward.canonical_winner for r in grp)
            )
            num_prompts = len(cat_groups)
            prompt_acc = prompts_passed / num_prompts if num_prompts else 0.0
            total_prompts += num_prompts
            total_prompts_passed += prompts_passed

            per_category[cat] = {
                "count": len(cat_records),
                "num_prompts": num_prompts,
                "pairwise_accuracy": round(pairwise_acc, 4),
                "prompt_accuracy": round(prompt_acc, 4),
            }

        overall_prompt_acc = total_prompts_passed / total_prompts if total_prompts else 0.0
        cats_with_prompts = [s for s in per_category.values() if s["num_prompts"] > 0]
        cat_avg_prompt = (
            sum(stats["prompt_accuracy"] for stats in cats_with_prompts)
            / len(cats_with_prompts)
            if cats_with_prompts
            else 0.0
        )
        return {
            "type": "rewardbench-v2",
            "per_category": per_category,
            "total_prompts": total_prompts,
            "incomplete_groups": incomplete_groups,
            "overall_prompt_accuracy": round(overall_prompt_acc, 4),
            "category_averaged_score": round(cat_avg_prompt, 4),
        }

    if benchmark == "helpsteer2":
        by_strength: dict[int, list[EvalRecord]] = defaultdict(list)
        for r in records:
            raw = r.metadata.get("preference_strength")
            if raw is None:
                continue
            try:
                abs_val = abs(int(raw))
            except (TypeError, ValueError):
                continue
            by_strength[abs_val].append(r)

        if not by_strength:
            return {}

        breakdown: dict[str, Any] = {}
        for s in HS2_STRENGTH_ORDER:
            if s in by_strength:
                label = f"±{s}" if s > 0 else "0"
                breakdown[label] = _compute_slice_stats(by_strength[s])
        return {
            "type": "helpsteer2",
            "by_preference_strength": breakdown,
        }

    return {}


def _validate_homogeneous_records(records: list[EvalRecord]) -> None:
    first = records[0]
    first_bench = first.benchmark.strip().lower().replace("_", "-")
    seen_ids: set[str] = set()
    for r in records:
        if r.sample_id in seen_ids:
            raise ValueError(f"Duplicate sample_id found in judgments: {r.sample_id!r}")
        seen_ids.add(r.sample_id)

        bench = r.benchmark.strip().lower().replace("_", "-")
        if bench != first_bench:
            raise ValueError(
                f"Mixed benchmarks in judgments file: {first_bench!r} and {bench!r}."
            )
        if r.model_name != first.model_name:
            raise ValueError(
                f"Mixed model_name in judgments file: {first.model_name!r} and {r.model_name!r}."
            )
        if r.prompt_policy != first.prompt_policy:
            raise ValueError(
                f"Mixed prompt_policy in judgments file: {first.prompt_policy!r} and {r.prompt_policy!r}."
            )
        if r.temperature != first.temperature:
            raise ValueError(
                f"Mixed temperature in judgments file: {first.temperature} and {r.temperature}."
            )
        if r.seed != first.seed:
            raise ValueError(
                f"Mixed seed in judgments file: {first.seed} and {r.seed}."
            )


def compute_metrics(records: list[EvalRecord]) -> dict[str, Any]:
    """Compute scientific judge-quality, consistency, and bias metrics."""
    n = len(records)
    if n == 0:
        raise ValueError("Cannot compute metrics on an empty record list.")
    _validate_homogeneous_records(records)

    human = [r.human_winner for r in records]
    fwd = [r.forward.canonical_winner for r in records]
    swap = [r.swapped.canonical_winner for r in records]

    fwd_agree = sum(1 for h, f in zip(human, fwd) if h == f) / n
    swap_agree = sum(1 for h, s in zip(human, swap) if h == s) / n

    consistent = [r for r in records if r.is_consistent]
    consistency_rate = len(consistent) / n
    consistent_agree = (
        sum(1 for r in consistent if r.human_winner == r.forward.canonical_winner)
        / len(consistent)
        if consistent
        else 0.0
    )

    # Position bias among inconsistent pairs
    inconsistent = [r for r in records if not r.is_consistent]
    first_pos_bias = sum(
        1 for r in inconsistent if r.forward.raw_winner == "A" and r.swapped.raw_winner == "A"
    )
    second_pos_bias = sum(
        1 for r in inconsistent if r.forward.raw_winner == "B" and r.swapped.raw_winner == "B"
    )
    other_flip = len(inconsistent) - first_pos_bias - second_pos_bias

    # Length bias on the common eligible subset (both human and forward judge non-tie, differing lengths)
    length_eligible = [
        r
        for r in records
        if r.human_winner in ("A", "B")
        and r.forward.canonical_winner in ("A", "B")
        and r.len_a != r.len_b
    ]
    human_picks_longer = (
        sum(
            1
            for r in length_eligible
            if (r.human_winner == "A" and r.len_a > r.len_b)
            or (r.human_winner == "B" and r.len_b > r.len_a)
        )
        / len(length_eligible)
        if length_eligible
        else 0.0
    )
    judge_picks_longer = (
        sum(
            1
            for r in length_eligible
            if (r.forward.canonical_winner == "A" and r.len_a > r.len_b)
            or (r.forward.canonical_winner == "B" and r.len_b > r.len_a)
        )
        / len(length_eligible)
        if length_eligible
        else 0.0
    )

    avg_latency = (
        sum(r.forward.latency_sec + r.swapped.latency_sec for r in records) / (2 * n)
    )

    total_judgments = 2 * n
    parse_failures = sum(
        (1 if r.forward.canonical_winner == "invalid" else 0)
        + (1 if r.swapped.canonical_winner == "invalid" else 0)
        for r in records
    )
    parse_failure_rate = parse_failures / total_judgments

    result: dict[str, Any] = {
        "model_name": records[0].model_name,
        "dataset": records[0].dataset,
        "benchmark": records[0].benchmark,
        "prompt_policy": records[0].prompt_policy,
        "num_samples": n,
        "run_config": {
            "temperature": records[0].temperature,
            "seed": records[0].seed,
            "timestamp": records[0].timestamp,
        },
        "agreement": {
            "forward_accuracy": round(fwd_agree, 4),
            "forward_cohens_kappa": round(cohens_kappa(human, fwd), 4),
            "swapped_accuracy": round(swap_agree, 4),
            "swapped_cohens_kappa": round(cohens_kappa(human, swap), 4),
            "consistent_only_accuracy": round(consistent_agree, 4),
        },
        "position_bias": {
            "consistency_rate": round(consistency_rate, 4),
            "num_consistent": len(consistent),
            "num_inconsistent": len(inconsistent),
            "always_first_slot": first_pos_bias,
            "always_second_slot": second_pos_bias,
            "other_inconsistent": other_flip,
        },
        "length_bias": {
            "human_picks_longer_rate": round(human_picks_longer, 4),
            "judge_picks_longer_rate": round(judge_picks_longer, 4),
            "length_bias_delta": round(judge_picks_longer - human_picks_longer, 4),
            "num_eligible": len(length_eligible),
        },
        "parse_failures": {
            "count": parse_failures,
            "total_judgments": total_judgments,
            "rate": round(parse_failure_rate, 4),
        },
        "latency": {
            "mean_sec_per_call": round(avg_latency, 3),
        },
        "confusion_matrix_forward": confusion_matrix(human, fwd),
    }

    bench_metrics = _compute_benchmark_metrics(records)
    if bench_metrics:
        result["benchmark_metrics"] = bench_metrics

    return result
