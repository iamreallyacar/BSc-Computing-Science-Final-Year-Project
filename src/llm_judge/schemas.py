from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

WinnerLabel = Literal["A", "B", "tie"]
BinaryWinnerLabel = Literal["A", "B"]
VerdictLabel = Literal["A", "B", "tie", "invalid"]
PresentationOrder = Literal["AB", "BA"]
PromptPolicy = Literal["allow_tie", "forced_choice"]
BenchmarkName = Literal["mt-bench", "rewardbench-v1", "rewardbench-v2", "helpsteer2"]

SUPPORTED_BENCHMARKS: tuple[BenchmarkName, ...] = (
    "mt-bench",
    "rewardbench-v1",
    "rewardbench-v2",
    "helpsteer2",
)


def _normalize_winner(value: Any) -> Any:
    if isinstance(value, str):
        stripped = value.strip()
        if stripped.lower() == "tie":
            return "tie"
        if stripped.upper() in ("A", "B"):
            return stripped.upper()
    return value


class PairwiseSample(BaseModel):
    """Unified pairwise comparison sample shared across all benchmarks."""

    sample_id: str
    pair_id: str | None = None
    benchmark: str = "mt-bench"
    dataset: str = "mt_bench"
    group_id: str | None = None
    category: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    question_id: int | None = None
    turn: int = 1
    prior_prompt: str | None = None
    prior_response_a: str | None = None
    prior_response_b: str | None = None
    prompt: str
    response_a: str
    response_b: str
    model_a: str = ""
    model_b: str = ""
    human_winner: WinnerLabel
    ground_truth: WinnerLabel | None = None

    @model_validator(mode="before")
    @classmethod
    def _sync_aliases_before(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        if "sample_id" not in out and "pair_id" in out and out["pair_id"] is not None:
            out["sample_id"] = out["pair_id"]
        if "pair_id" not in out and "sample_id" in out:
            out["pair_id"] = out["sample_id"]
        if "human_winner" not in out and "ground_truth" in out and out["ground_truth"] is not None:
            out["human_winner"] = out["ground_truth"]
        if "human_winner" in out:
            out["human_winner"] = _normalize_winner(out["human_winner"])
        if "ground_truth" in out and out["ground_truth"] is not None:
            out["ground_truth"] = _normalize_winner(out["ground_truth"])
        if "benchmark" in out and "dataset" not in out:
            out["dataset"] = str(out["benchmark"]).replace("-", "_")
        elif "dataset" in out and "benchmark" not in out:
            out["benchmark"] = str(out["dataset"]).replace("_", "-")
        return out

    @model_validator(mode="after")
    def _sync_aliases_after(self) -> "PairwiseSample":
        if self.pair_id is None:
            self.pair_id = self.sample_id
        if self.ground_truth is None:
            self.ground_truth = self.human_winner
        return self


class JudgeVerdict(BaseModel):
    """Structured JSON output returned by the LLM judge (allow_tie policy)."""

    reasoning: str = Field(
        description="Brief, objective explanation comparing Assistant A and Assistant B."
    )
    winner: WinnerLabel = Field(
        description='Which assistant gave the better response: "A", "B", or "tie".'
    )


class ForcedChoiceVerdict(BaseModel):
    """Structured JSON output returned by the LLM judge (forced_choice policy)."""

    reasoning: str = Field(
        description="Brief, objective explanation comparing Assistant A and Assistant B."
    )
    winner: BinaryWinnerLabel = Field(
        description='Which assistant gave the better response: "A" or "B". Ties are not allowed.'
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
    benchmark: str = "mt-bench"
    prompt_policy: PromptPolicy = "allow_tie"
    group_id: str | None = None
    category: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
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

    @model_validator(mode="before")
    @classmethod
    def _sync_benchmark_before(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        out = dict(data)
        if "benchmark" not in out and "dataset" in out:
            out["benchmark"] = str(out["dataset"]).replace("_", "-")
        return out
