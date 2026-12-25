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


def _normalize_benchmark(value: Any) -> str:
    if not isinstance(value, str):
        raise ValueError(f"Unsupported benchmark: {value!r}")
    normalized = value.strip().lower().replace("_", "-")
    if normalized not in SUPPORTED_BENCHMARKS:
        raise ValueError(
            f"Unsupported benchmark {value!r}. Expected one of: {', '.join(SUPPORTED_BENCHMARKS)}"
        )
    return normalized


class PairwiseSample(BaseModel):
    """Unified pairwise comparison sample shared across all benchmarks."""

    sample_id: str
    pair_id: str | None = None
    benchmark: BenchmarkName = "mt-bench"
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
        if "benchmark" in out:
            norm = _normalize_benchmark(out["benchmark"])
            out["benchmark"] = norm
            if "dataset" not in out:
                out["dataset"] = norm.replace("-", "_")
        elif "dataset" in out:
            norm = _normalize_benchmark(out["dataset"])
            out["benchmark"] = norm
        return out

    @model_validator(mode="after")
    def _sync_aliases_after(self) -> "PairwiseSample":
        if not self.sample_id.strip():
            raise ValueError("sample_id must be non-empty")
        if self.pair_id is None:
            self.pair_id = self.sample_id
        elif self.pair_id != self.sample_id:
            raise ValueError(f"Conflicting sample_id ({self.sample_id!r}) and pair_id ({self.pair_id!r})")
        if self.ground_truth is None:
            self.ground_truth = self.human_winner
        elif self.ground_truth != self.human_winner:
            raise ValueError(
                f"Conflicting human_winner ({self.human_winner!r}) and ground_truth ({self.ground_truth!r})"
            )
        if not self.prompt.strip():
            raise ValueError("prompt must be non-empty")
        if not self.response_a.strip() or not self.response_b.strip():
            raise ValueError("response_a and response_b must be non-empty")
        if self.turn == 2:
            if (
                not (self.prior_prompt and self.prior_prompt.strip())
                or not (self.prior_response_a and self.prior_response_a.strip())
                or not (self.prior_response_b and self.prior_response_b.strip())
            ):
                raise ValueError(
                    "Turn 2 samples require non-empty prior_prompt, prior_response_a, and prior_response_b"
                )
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
    benchmark: BenchmarkName = "mt-bench"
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
        if "benchmark" in out:
            out["benchmark"] = _normalize_benchmark(out["benchmark"])
        elif "dataset" in out:
            out["benchmark"] = _normalize_benchmark(out["dataset"])
        return out

    @model_validator(mode="after")
    def _validate_consistency(self) -> "EvalRecord":
        expected = (
            self.forward.canonical_winner != "invalid"
            and self.swapped.canonical_winner != "invalid"
            and self.forward.canonical_winner == self.swapped.canonical_winner
        )
        if self.is_consistent != expected:
            raise ValueError(
                f"Contradictory is_consistent={self.is_consistent} for "
                f"forward={self.forward.canonical_winner}, swapped={self.swapped.canonical_winner}"
            )
        return self


class AgreementSummary(BaseModel):
    forward_accuracy: float
    forward_cohens_kappa: float
    swapped_accuracy: float
    swapped_cohens_kappa: float
    consistent_only_accuracy: float


class PositionBiasSummary(BaseModel):
    consistency_rate: float
    num_consistent: int
    num_inconsistent: int
    always_first_slot: int
    always_second_slot: int
    other_inconsistent: int


class LengthBiasSummary(BaseModel):
    human_picks_longer_rate: float
    judge_picks_longer_rate: float
    length_bias_delta: float
    num_eligible: int | None = None


class ParseFailuresSummary(BaseModel):
    count: int
    total_judgments: int
    rate: float


class RunSummarySchema(BaseModel):
    """Schema validating persisted summary.json files."""

    model_name: str
    dataset: str = ""
    benchmark: str = "mt-bench"
    prompt_policy: str = "allow_tie"
    num_samples: int
    run_config: dict[str, Any] = Field(default_factory=dict)
    agreement: AgreementSummary
    position_bias: PositionBiasSummary
    length_bias: LengthBiasSummary
    parse_failures: ParseFailuresSummary
    latency: dict[str, Any] = Field(default_factory=dict)
    confusion_matrix_forward: dict[str, Any] = Field(default_factory=dict)
    benchmark_metrics: dict[str, Any] | None = None
