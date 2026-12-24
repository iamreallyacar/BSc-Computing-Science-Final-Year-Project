from datetime import datetime, timezone
from typing import Literal
from pydantic import BaseModel, Field

WinnerLabel = Literal["A", "B", "tie"]
VerdictLabel = Literal["A", "B", "tie", "invalid"]
PresentationOrder = Literal["AB", "BA"]


class PairwiseSample(BaseModel):
    """A single human-annotated pairwise comparison example."""

    sample_id: str
    dataset: str = "mt_bench"
    question_id: int
    turn: int = 1
    prior_prompt: str | None = None
    prior_response_a: str | None = None
    prior_response_b: str | None = None
    prompt: str
    response_a: str
    response_b: str
    model_a: str
    model_b: str
    human_winner: WinnerLabel


class JudgeVerdict(BaseModel):
    """Structured JSON output returned by the LLM judge."""

    reasoning: str = Field(
        description="Brief, objective explanation comparing Assistant A and Assistant B."
    )
    winner: WinnerLabel = Field(
        description='Which assistant gave the better response: "A", "B", or "tie".'
    )


class SinglePassResult(BaseModel):
    """Result of one judge call (either forward A/B or swapped B/A)."""

    order: PresentationOrder = "AB"
    raw_output: str = ""
    raw_winner: VerdictLabel
    canonical_winner: VerdictLabel
    reasoning: str = ""
    parse_error: str | None = None
    latency_sec: float


class EvalRecord(BaseModel):
    """Complete evaluation record for one sample (both forward and swapped passes)."""

    sample_id: str
    dataset: str
    model_name: str
    temperature: float = 0.0
    seed: int | None = None
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    human_winner: WinnerLabel
    len_a: int
    len_b: int
    forward: SinglePassResult
    swapped: SinglePassResult
    is_consistent: bool
