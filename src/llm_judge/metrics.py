from collections import Counter
from typing import Any

from llm_judge.schemas import EvalRecord, WinnerLabel

LABELS: tuple[WinnerLabel, ...] = ("A", "B", "tie")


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


def compute_metrics(records: list[EvalRecord]) -> dict[str, Any]:
    """Compute scientific judge-quality, consistency, and bias metrics."""
    n = len(records)
    if n == 0:
        raise ValueError("Cannot compute metrics on an empty record list.")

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

    # Length bias (on non-tie decisions where responses differ in length)
    human_non_tie = [r for r in records if r.human_winner in ("A", "B") and r.len_a != r.len_b]
    human_picks_longer = (
        sum(
            1
            for r in human_non_tie
            if (r.human_winner == "A" and r.len_a > r.len_b)
            or (r.human_winner == "B" and r.len_b > r.len_a)
        )
        / len(human_non_tie)
        if human_non_tie
        else 0.0
    )

    judge_non_tie = [
        r for r in records if r.forward.canonical_winner in ("A", "B") and r.len_a != r.len_b
    ]
    judge_picks_longer = (
        sum(
            1
            for r in judge_non_tie
            if (r.forward.canonical_winner == "A" and r.len_a > r.len_b)
            or (r.forward.canonical_winner == "B" and r.len_b > r.len_a)
        )
        / len(judge_non_tie)
        if judge_non_tie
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

    return {
        "model_name": records[0].model_name,
        "dataset": records[0].dataset,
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
