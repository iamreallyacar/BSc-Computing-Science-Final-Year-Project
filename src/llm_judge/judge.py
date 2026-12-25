import fcntl
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from pydantic import ValidationError

from llm_judge.client import LlamaServerClient
from llm_judge.schemas import (
    EvalRecord,
    ForcedChoiceVerdict,
    JudgeVerdict,
    PairwiseSample,
    PresentationOrder,
    PromptPolicy,
    SinglePassResult,
    VerdictLabel,
)

FORCED_CHOICE_BENCHMARKS: frozenset[str] = frozenset(
    {"rewardbench-v1", "rewardbench-v2", "rewardbench_v1", "rewardbench_v2"}
)

SYSTEM_PROMPT = """\
You are an impartial judge evaluating the quality of responses provided by two AI assistants to a user question.
Judge based on helpfulness, relevance, accuracy, depth, and clarity.
Avoid any position bias and do not let the length of a response unfairly influence your decision.
Respond ONLY with valid JSON matching the required schema."""

USER_PROMPT_TEMPLATE = """\
[User Question]
{prompt}

[The Start of Assistant A's Answer]
{response_a}
[The End of Assistant A's Answer]

[The Start of Assistant B's Answer]
{response_b}
[The End of Assistant B's Answer]

Compare Assistant A and Assistant B, explain your reasoning briefly, and choose the winner ("A", "B", or "tie")."""

USER_PROMPT_FORCED_CHOICE_TEMPLATE = """\
[User Question]
{prompt}

[The Start of Assistant A's Answer]
{response_a}
[The End of Assistant A's Answer]

[The Start of Assistant B's Answer]
{response_b}
[The End of Assistant B's Answer]

Compare Assistant A and Assistant B, explain your reasoning briefly, and choose the better response ("A" or "B"). Ties are not allowed; you must pick either "A" or "B"."""

USER_PROMPT_TURN2_TEMPLATE = """\
[Prior User Question (Turn 1)]
{prior_prompt}

[The Start of Assistant A's Turn 1 Answer]
{prior_response_a}
[The End of Assistant A's Turn 1 Answer]

[The Start of Assistant B's Turn 1 Answer]
{prior_response_b}
[The End of Assistant B's Turn 1 Answer]

[Follow-Up User Question (Turn 2)]
{prompt}

[The Start of Assistant A's Turn 2 Answer]
{response_a}
[The End of Assistant A's Turn 2 Answer]

[The Start of Assistant B's Turn 2 Answer]
{response_b}
[The End of Assistant B's Turn 2 Answer]

Evaluate the Turn 2 answers in the context of Turn 1. Compare Assistant A and Assistant B, explain your reasoning briefly, and choose the winner ("A", "B", or "tie")."""

USER_PROMPT_TURN2_FORCED_CHOICE_TEMPLATE = """\
[Prior User Question (Turn 1)]
{prior_prompt}

[The Start of Assistant A's Turn 1 Answer]
{prior_response_a}
[The End of Assistant A's Turn 1 Answer]

[The Start of Assistant B's Turn 1 Answer]
{prior_response_b}
[The End of Assistant B's Turn 1 Answer]

[Follow-Up User Question (Turn 2)]
{prompt}

[The Start of Assistant A's Turn 2 Answer]
{response_a}
[The End of Assistant A's Turn 2 Answer]

[The Start of Assistant B's Turn 2 Answer]
{response_b}
[The End of Assistant B's Turn 2 Answer]

Evaluate the Turn 2 answers in the context of Turn 1. Compare Assistant A and Assistant B, explain your reasoning briefly, and choose the better response ("A" or "B"). Ties are not allowed; you must pick either "A" or "B"."""


def get_prompt_policy(benchmark: str) -> PromptPolicy:
    """Return forced_choice for binary benchmarks (RewardBench v1/v2), allow_tie otherwise."""
    if benchmark.strip().lower() in FORCED_CHOICE_BENCHMARKS:
        return "forced_choice"
    return "allow_tie"


def invert_label(label: VerdictLabel) -> VerdictLabel:
    if label == "A":
        return "B"
    if label == "B":
        return "A"
    return label


def _format_user_prompt(
    sample: PairwiseSample,
    order: PresentationOrder,
    policy: PromptPolicy = "allow_tie",
) -> str:
    if order == "AB":
        resp_a, resp_b = sample.response_a, sample.response_b
        prior_a, prior_b = sample.prior_response_a, sample.prior_response_b
    else:
        resp_a, resp_b = sample.response_b, sample.response_a
        prior_a, prior_b = sample.prior_response_b, sample.prior_response_a

    if sample.turn == 2:
        if not (sample.prior_prompt and sample.prior_response_a and sample.prior_response_b):
            raise ValueError(f"Turn 2 sample {sample.sample_id} is missing prior turn context.")
        template = (
            USER_PROMPT_TURN2_FORCED_CHOICE_TEMPLATE
            if policy == "forced_choice"
            else USER_PROMPT_TURN2_TEMPLATE
        )
        return template.format(
            prior_prompt=sample.prior_prompt,
            prior_response_a=prior_a,
            prior_response_b=prior_b,
            prompt=sample.prompt,
            response_a=resp_a,
            response_b=resp_b,
        )

    template = (
        USER_PROMPT_FORCED_CHOICE_TEMPLATE
        if policy == "forced_choice"
        else USER_PROMPT_TEMPLATE
    )
    return template.format(
        prompt=sample.prompt,
        response_a=resp_a,
        response_b=resp_b,
    )


def _run_single_pass(
    client: LlamaServerClient,
    sample: PairwiseSample,
    order: PresentationOrder,
    temperature: float,
    seed: int | None,
    policy: PromptPolicy = "allow_tie",
) -> SinglePassResult:
    user_prompt = _format_user_prompt(sample, order, policy=policy)
    schema_cls = ForcedChoiceVerdict if policy == "forced_choice" else JudgeVerdict
    verdict, raw_output, parse_error, latency = client.complete_json_safe(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=user_prompt,
        schema_cls=schema_cls,
        temperature=temperature,
        seed=seed,
    )
    if verdict is None:
        return SinglePassResult(
            order=order,
            raw_output=raw_output,
            raw_winner="invalid",
            canonical_winner="invalid",
            reasoning="",
            parse_error=parse_error or "Unknown parse error",
            latency_sec=latency,
        )

    canonical: VerdictLabel = (
        verdict.winner if order == "AB" else invert_label(verdict.winner)
    )
    return SinglePassResult(
        order=order,
        raw_output=raw_output,
        raw_winner=verdict.winner,
        canonical_winner=canonical,
        reasoning=verdict.reasoning,
        parse_error=None,
        latency_sec=latency,
    )


def evaluate_sample(
    client: LlamaServerClient,
    sample: PairwiseSample,
    model_name: str,
    temperature: float = 0.0,
    seed: int | None = None,
) -> EvalRecord:
    """Evaluate a single pair in both (A, B) and (B, A) order to measure position bias."""
    policy = get_prompt_policy(sample.benchmark)
    forward = _run_single_pass(
        client=client,
        sample=sample,
        order="AB",
        temperature=temperature,
        seed=seed,
        policy=policy,
    )
    swapped = _run_single_pass(
        client=client,
        sample=sample,
        order="BA",
        temperature=temperature,
        seed=seed,
        policy=policy,
    )

    is_consistent = (
        forward.canonical_winner != "invalid"
        and swapped.canonical_winner != "invalid"
        and forward.canonical_winner == swapped.canonical_winner
    )

    return EvalRecord(
        sample_id=sample.sample_id,
        dataset=sample.dataset,
        benchmark=sample.benchmark,
        prompt_policy=policy,
        group_id=sample.group_id,
        category=sample.category,
        metadata=sample.metadata,
        model_name=model_name,
        temperature=temperature,
        seed=seed,
        timestamp=datetime.now(timezone.utc).isoformat(),
        human_winner=sample.human_winner,
        len_a=len(sample.response_a),
        len_b=len(sample.response_b),
        forward=forward,
        swapped=swapped,
        is_consistent=is_consistent,
    )


def _load_and_repair_existing(output_path: Path) -> list[EvalRecord]:
    """Load existing EvalRecords, truncating an incomplete/corrupt trailing line if present."""
    if not output_path.exists():
        return []

    try:
        raw_bytes = output_path.read_bytes()
    except OSError as exc:
        raise ValueError(f"Could not read existing judgments file {output_path}: {exc}") from exc

    if not raw_bytes:
        return []

    raw_lines = raw_bytes.splitlines(keepends=True)
    non_empty_indices = [i for i, b in enumerate(raw_lines) if b.strip()]
    if not non_empty_indices:
        return []

    last_non_empty_idx = non_empty_indices[-1]
    records: list[EvalRecord] = []
    valid_bytes_end = 0
    truncated_tail = False
    offset = 0

    for idx, raw_line in enumerate(raw_lines):
        next_offset = offset + len(raw_line)
        if not raw_line.strip():
            valid_bytes_end = next_offset
            offset = next_offset
            continue
        try:
            text = raw_line.decode("utf-8").strip()
            rec = EvalRecord.model_validate(json.loads(text))
        except (UnicodeDecodeError, json.JSONDecodeError, ValidationError, TypeError) as exc:
            if idx == last_non_empty_idx:
                truncated_tail = True
                break
            raise ValueError(
                f"Corrupted judgments file {output_path} at line {idx + 1}: {exc}"
            ) from exc
        records.append(rec)
        valid_bytes_end = next_offset
        offset = next_offset

    needs_newline = valid_bytes_end > 0 and not raw_bytes[:valid_bytes_end].endswith(b"\n")
    if truncated_tail or needs_newline:
        repaired = raw_bytes[:valid_bytes_end]
        if needs_newline:
            repaired += b"\n"
        with output_path.open("wb") as f:
            f.write(repaired)
            f.flush()
            os.fsync(f.fileno())
        if truncated_tail:
            print(
                f"Recovered {output_path}: removed incomplete trailing record; "
                f"keeping {len(records)} completed record(s)."
            )

    return records


def load_completed_ids(output_path: Path) -> set[str]:
    return {rec.sample_id for rec in _load_and_repair_existing(output_path)}


def _validate_samples_for_run(samples: list[PairwiseSample]) -> tuple[str, PromptPolicy]:
    if not samples:
        raise ValueError("Dataset contains no samples to judge.")

    seen_ids: set[str] = set()
    benchmarks: set[str] = set()
    for sample in samples:
        if sample.sample_id in seen_ids:
            raise ValueError(f"Dataset contains duplicate sample_id: {sample.sample_id!r}")
        seen_ids.add(sample.sample_id)
        benchmarks.add(sample.benchmark)

    if len(benchmarks) > 1:
        raise ValueError(
            f"Dataset mixes multiple benchmarks ({', '.join(sorted(benchmarks))}); "
            "each run must evaluate a single benchmark."
        )
    benchmark = next(iter(benchmarks))
    return benchmark, get_prompt_policy(benchmark)


def _validate_resume_compatibility(
    existing: list[EvalRecord],
    *,
    benchmark: str,
    policy: PromptPolicy,
    model_name: str,
    temperature: float,
    seed: int | None,
) -> None:
    if not existing:
        return
    first = existing[0]
    mismatches: list[str] = []
    if first.benchmark != benchmark:
        mismatches.append(f"benchmark (existing={first.benchmark!r}, requested={benchmark!r})")
    if first.prompt_policy != policy:
        mismatches.append(f"prompt_policy (existing={first.prompt_policy!r}, requested={policy!r})")
    if first.model_name != model_name:
        mismatches.append(f"model_name (existing={first.model_name!r}, requested={model_name!r})")
    if first.temperature != temperature:
        mismatches.append(f"temperature (existing={first.temperature}, requested={temperature})")
    if first.seed != seed:
        mismatches.append(f"seed (existing={first.seed}, requested={seed})")
    if mismatches:
        raise ValueError(
            "Cannot resume run with mismatched configuration: " + ", ".join(mismatches)
        )


def run_benchmark(
    samples: list[PairwiseSample],
    output_path: Path,
    base_url: str,
    model_name: str,
    temperature: float = 0.0,
    seed: int | None = 42,
) -> int:
    """Run pairwise judging over all samples, resuming if output_path already exists."""
    benchmark_label, policy = _validate_samples_for_run(samples)

    with LlamaServerClient(base_url=base_url, model=model_name) as client:
        client.check_health()

        output_path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = output_path.parent / ".run.lock"
        with lock_path.open("a+", encoding="utf-8") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                existing = _load_and_repair_existing(output_path)
                _validate_resume_compatibility(
                    existing,
                    benchmark=benchmark_label,
                    policy=policy,
                    model_name=model_name,
                    temperature=temperature,
                    seed=seed,
                )
                completed = {rec.sample_id for rec in existing}
                remaining = [s for s in samples if s.sample_id not in completed]

                if not remaining:
                    print(f"All {len(samples)} samples already completed in {output_path}.")
                    return 0

                print(
                    f"Running {len(remaining)} samples ({len(completed)} already done) "
                    f"[{benchmark_label}, policy={policy}] -> {output_path}"
                )
                written = 0
                with output_path.open("a", encoding="utf-8") as out:
                    for idx, sample in enumerate(remaining, start=1):
                        record = evaluate_sample(
                            client=client,
                            sample=sample,
                            model_name=model_name,
                            temperature=temperature,
                            seed=seed,
                        )
                        out.write(record.model_dump_json() + "\n")
                        out.flush()
                        os.fsync(out.fileno())
                        written += 1
                        if (
                            record.forward.canonical_winner == "invalid"
                            or record.swapped.canonical_winner == "invalid"
                        ):
                            status = "INVALID"
                        elif record.is_consistent:
                            status = "consistent"
                        else:
                            status = "FLIPPED"
                        print(
                            f"[{idx}/{len(remaining)}] {sample.sample_id} | "
                            f"human={record.human_winner} fwd={record.forward.canonical_winner} "
                            f"swap={record.swapped.canonical_winner} ({status}) | "
                            f"{record.forward.latency_sec + record.swapped.latency_sec:.1f}s"
                        )
                if written > 0:
                    # Invalidate stale evaluation summaries so dashboard/users re-evaluate.
                    for stale_name in ("summary.json", "summary.md"):
                        stale_path = output_path.parent / stale_name
                        if stale_path.exists():
                            stale_path.unlink(missing_ok=True)
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)
    print(f"Completed {written} samples. Judgments saved to {output_path}")
    return written
