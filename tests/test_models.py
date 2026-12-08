"""Unit tests for the Pydantic schemas."""

import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from faultline.models import (
    CaseResult,
    CasesFileError,
    FailureType,
    RunSummary,
    TestCase,
    load_cases,
)


def _case(case_id: str, **overrides: Any) -> dict[str, Any]:
    return {
        "id": case_id,
        "category": "unanswerable",
        "question": "Q?",
        "expected_behavior": "Refuses.",
        **overrides,
    }


def _write_cases(tmp_path: Path, data: Any) -> Path:
    path = tmp_path / "cases.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _load_error(path: Path) -> str:
    with pytest.raises(CasesFileError) as exc_info:
        load_cases(path)
    return str(exc_info.value)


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


def test_load_cases_returns_valid_cases(tmp_path: Path) -> None:
    path = _write_cases(tmp_path, [_case("c1"), _case("c2", must_contain=["30 days"])])

    cases = load_cases(path)

    assert [c.id for c in cases] == ["c1", "c2"]
    assert cases[1].must_contain == ["30 days"]


def test_load_cases_rejects_duplicate_ids(tmp_path: Path) -> None:
    path = _write_cases(tmp_path, [_case("c1"), _case("c2"), _case("c1")])

    message = _load_error(path)

    assert "case 3 (id 'c1'): duplicate id, already used by case 1" in message


def test_load_cases_rejects_missing_field(tmp_path: Path) -> None:
    case = _case("c1")
    del case["question"]
    path = _write_cases(tmp_path, [case])

    message = _load_error(path)

    assert "case 1 (id 'c1'): question: Field required" in message


def test_load_cases_rejects_wrong_type(tmp_path: Path) -> None:
    path = _write_cases(tmp_path, [_case("c1", must_contain="30 days")])

    message = _load_error(path)

    assert "case 1 (id 'c1'): must_contain: Input should be a valid list" in message


def test_load_cases_reports_every_problem(tmp_path: Path) -> None:
    missing = _case("c2")
    del missing["category"]
    path = _write_cases(tmp_path, [_case("c1", question=123), missing, _case("c1")])

    message = _load_error(path)

    assert f"{path} has 3 problem(s):" in message
    assert "case 1 (id 'c1'): question: Input should be a valid string" in message
    assert "case 2 (id 'c2'): category: Field required" in message
    assert "case 3 (id 'c1'): duplicate id, already used by case 1" in message


def test_load_cases_rejects_invalid_json(tmp_path: Path) -> None:
    path = tmp_path / "cases.json"
    path.write_text('[{"id": "c1",}]', encoding="utf-8")

    assert "invalid JSON at line 1" in _load_error(path)


def test_load_cases_rejects_non_list(tmp_path: Path) -> None:
    path = _write_cases(tmp_path, _case("c1"))

    assert "expected a list of cases, got dict" in _load_error(path)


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
