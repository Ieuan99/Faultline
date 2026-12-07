"""Unit tests for the Pydantic schemas."""

import pytest
from pydantic import ValidationError

from faultline.models import CaseResult, FailureType, RunSummary, TestCase


def _result(case_id: str, passed: bool, latency_ms: int, cost_usd: float = 0.01) -> CaseResult:
    return CaseResult(
        run_id="run_1",
        case_id=case_id,
        retrieved_chunks=[],
        actual_answer="answer",
        passed=passed,
        failure_type=FailureType.NONE if passed else FailureType.HALLUCINATION,
        judge_reason="reason",
        latency_ms=latency_ms,
        cost_usd=cost_usd,
    )


def test_test_case_defaults_optional_lists() -> None:
    case = TestCase(id="c1", category="unanswerable", question="Q?", expected_behavior="Refuses.")

    assert case.must_contain == []
    assert case.must_not_contain == []
    assert case.max_latency_ms is None


def test_test_case_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        TestCase.model_validate(
            {
                "id": "c1",
                "category": "x",
                "question": "Q?",
                "expected_behavior": "B",
                "must_contians": ["typo"],
            }
        )


def test_case_result_rejects_passed_with_failure_type() -> None:
    with pytest.raises(ValidationError):
        CaseResult(
            run_id="r",
            case_id="c",
            retrieved_chunks=[],
            actual_answer="a",
            passed=True,
            failure_type=FailureType.HALLUCINATION,
            judge_reason="r",
            latency_ms=1,
            cost_usd=0,
        )


def test_run_summary_from_results() -> None:
    results = [_result("a", True, 100), _result("b", False, 300), _result("c", True, 200)]

    summary = RunSummary.from_results("run_1", "baseline", results)

    assert summary.total == 3
    assert summary.passed == 2
    assert summary.pass_rate == pytest.approx(2 / 3)
    assert summary.p50_latency_ms == 200
    assert summary.total_cost_usd == pytest.approx(0.03)


def test_run_summary_empty_run() -> None:
    summary = RunSummary.from_results("run_1", "empty", [])

    assert summary.pass_rate == 0.0
    assert summary.p50_latency_ms == 0.0
