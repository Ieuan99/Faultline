"""Pydantic schemas: Config, TestCase, TargetResponse, CaseResult, RunSummary."""

from datetime import UTC, datetime
from enum import StrEnum
from statistics import median
from typing import Self

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class FailureType(StrEnum):
    NONE = "NONE"
    ASSERTION_FAIL = "ASSERTION_FAIL"
    RETRIEVAL_MISS = "RETRIEVAL_MISS"
    HALLUCINATION = "HALLUCINATION"
    FAILED_REFUSAL = "FAILED_REFUSAL"


class Config(BaseModel):
    """Settings loaded from faultline.yaml."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    target: str | None = None
    cases: str = "cases.json"
    judge_model: str = "gpt-4o-mini"
    concurrency: int = Field(default=5, ge=1)


class TestCase(BaseModel):
    """One adversarial case from cases.json."""

    __test__ = False  # stop pytest collecting this as a test class

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str = Field(min_length=1)
    category: str = Field(min_length=1)
    question: str = Field(min_length=1)
    expected_behavior: str = Field(min_length=1)
    must_contain: list[str] = Field(default_factory=list)
    must_not_contain: list[str] = Field(default_factory=list)
    max_latency_ms: int | None = Field(default=None, gt=0)


class TargetResponse(BaseModel):
    """What the target pipeline returns for one question."""

    answer: str
    chunks: list[str] = Field(default_factory=list)
    cost_usd: float = Field(default=0.0, ge=0)


class CaseResult(BaseModel):
    """The graded outcome of one case in one run."""

    run_id: str
    case_id: str
    retrieved_chunks: list[str]
    actual_answer: str
    passed: bool
    failure_type: FailureType
    judge_reason: str
    latency_ms: int = Field(ge=0)
    cost_usd: float = Field(ge=0)

    @model_validator(mode="after")
    def _passed_matches_failure_type(self) -> Self:
        if self.passed != (self.failure_type is FailureType.NONE):
            raise ValueError("passed must be True exactly when failure_type is NONE")
        return self


class RunSummary(BaseModel):
    """Aggregate stats for one run, shown after `run` and compared by `diff`."""

    run_id: str
    tag: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    total: int = Field(ge=0)
    passed: int = Field(ge=0)
    p50_latency_ms: float = Field(ge=0)
    total_cost_usd: float = Field(ge=0)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def pass_rate(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @classmethod
    def from_results(cls, run_id: str, tag: str, results: list[CaseResult]) -> Self:
        return cls(
            run_id=run_id,
            tag=tag,
            total=len(results),
            passed=sum(r.passed for r in results),
            p50_latency_ms=median(r.latency_ms for r in results) if results else 0.0,
            total_cost_usd=sum(r.cost_usd for r in results),
        )
