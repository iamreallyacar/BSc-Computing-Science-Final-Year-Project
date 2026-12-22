import json
from pathlib import Path

from llm_judge.client import LlamaServerClient
from llm_judge.schemas import (
    EvalRecord,
    JudgeVerdict,
    PairwiseSample,
    SinglePassResult,
    WinnerLabel,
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


def invert_label(label: WinnerLabel) -> WinnerLabel:
    if label == "A":
        return "B"
    if label == "B":
        return "A"
    return "tie"


def evaluate_sample(
    client: LlamaServerClient,
    sample: PairwiseSample,
    model_name: str,
    temperature: float = 0.0,
) -> EvalRecord:
    """Evaluate a single pair in both (A, B) and (B, A) order to measure position bias."""
    fwd_prompt = USER_PROMPT_TEMPLATE.format(
        prompt=sample.prompt,
        response_a=sample.response_a,
        response_b=sample.response_b,
    )
    fwd_verdict, fwd_latency = client.complete_json(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=fwd_prompt,
        schema_cls=JudgeVerdict,
        temperature=temperature,
    )
    forward = SinglePassResult(
        raw_winner=fwd_verdict.winner,
        canonical_winner=fwd_verdict.winner,
        reasoning=fwd_verdict.reasoning,
        latency_sec=fwd_latency,
    )

    swap_prompt = USER_PROMPT_TEMPLATE.format(
        prompt=sample.prompt,
        response_a=sample.response_b,
        response_b=sample.response_a,
    )
    swap_verdict, swap_latency = client.complete_json(
        system_prompt=SYSTEM_PROMPT,
        user_prompt=swap_prompt,
        schema_cls=JudgeVerdict,
        temperature=temperature,
    )
    swapped = SinglePassResult(
        raw_winner=swap_verdict.winner,
        canonical_winner=invert_label(swap_verdict.winner),
        reasoning=swap_verdict.reasoning,
        latency_sec=swap_latency,
    )

    return EvalRecord(
        sample_id=sample.sample_id,
        dataset=sample.dataset,
        model_name=model_name,
        human_winner=sample.human_winner,
        len_a=len(sample.response_a),
        len_b=len(sample.response_b),
        forward=forward,
        swapped=swapped,
        is_consistent=(forward.canonical_winner == swapped.canonical_winner),
    )


def load_completed_ids(output_path: Path) -> set[str]:
    if not output_path.exists():
        return set()
    completed: set[str] = set()
    with output_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                completed.add(json.loads(line)["sample_id"])
    return completed


def run_benchmark(
    samples: list[PairwiseSample],
    output_path: Path,
    base_url: str,
    model_name: str,
    temperature: float = 0.0,
) -> int:
    """Run pairwise judging over all samples, resuming if output_path already exists."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    completed = load_completed_ids(output_path)
    remaining = [s for s in samples if s.sample_id not in completed]

    if not remaining:
        print(f"All {len(samples)} samples already completed in {output_path}.")
        return 0

    print(
        f"Running {len(remaining)} samples ({len(completed)} already done) -> {output_path}"
    )
    written = 0
    with (
        LlamaServerClient(base_url=base_url, model=model_name) as client,
        output_path.open("a", encoding="utf-8") as out,
    ):
        for idx, sample in enumerate(remaining, start=1):
            record = evaluate_sample(
                client=client,
                sample=sample,
                model_name=model_name,
                temperature=temperature,
            )
            out.write(record.model_dump_json() + "\n")
            out.flush()
            written += 1
            status = "consistent" if record.is_consistent else "FLIPPED"
            print(
                f"[{idx}/{len(remaining)}] {sample.sample_id} | "
                f"human={record.human_winner} fwd={record.forward.canonical_winner} "
                f"swap={record.swapped.canonical_winner} ({status}) | "
                f"{record.forward.latency_sec + record.swapped.latency_sec:.1f}s"
            )
    return written
