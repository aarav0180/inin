"""Focused tests for evaluator execution and aggregate denominator handling."""

import pytest

from shopease_eval.engine import run_evaluators, summarize_results
from shopease_eval.loader import normalize_conversation
from shopease_eval.models import EvaluationResult, EvaluationStatus

from .helpers import simple_record


class FixedEvaluator:
    evaluator_id = "fixed"
    version = "1.0"
    severity = "low"

    def __init__(self, status: EvaluationStatus) -> None:
        self.status = status

    def evaluate(self, conversation):
        return EvaluationResult(
            conversation_id=conversation.conversation_id,
            evaluator_id=self.evaluator_id,
            evaluator_version=self.version,
            status=self.status,
            severity=self.severity,
        )


class RaisingEvaluator:
    evaluator_id = "raising"
    version = "1.0"
    severity = "high"

    def evaluate(self, conversation):
        raise RuntimeError("synthetic private content")


def test_runner_converts_evaluator_exception_to_sanitized_error() -> None:
    conversation = normalize_conversation(simple_record())

    result = run_evaluators([conversation], [RaisingEvaluator()])[0]

    assert result.status is EvaluationStatus.ERROR
    assert result.reason_codes == ("evaluator_error",)
    assert "synthetic private content" not in str(result.to_dict())


def test_runner_rejects_duplicate_evaluator_ids() -> None:
    conversation = normalize_conversation(simple_record())

    with pytest.raises(ValueError, match="IDs must be unique"):
        run_evaluators(
            [conversation],
            [
                FixedEvaluator(EvaluationStatus.PASS),
                FixedEvaluator(EvaluationStatus.FAIL),
            ],
        )


def test_summary_uses_applicable_denominator_and_lists_exclusions() -> None:
    conversation = normalize_conversation(simple_record())
    results = run_evaluators(
        [conversation] * 5,
        [
            FixedEvaluator(EvaluationStatus.PASS),
        ],
    )
    results[1] = EvaluationResult("test_001", "fixed", "1.0", EvaluationStatus.FAIL)
    results[2] = EvaluationResult("test_001", "fixed", "1.0", EvaluationStatus.NOT_APPLICABLE)
    # Use distinct conversation IDs so each synthetic outcome is one independent row.
    for index, result in enumerate(results):
        results[index] = EvaluationResult(
            conversation_id=f"test_{index:03d}",
            evaluator_id=result.evaluator_id,
            evaluator_version=result.evaluator_version,
            status=result.status,
        )

    summary = summarize_results(results, conversation_count=5, evaluator_ids=["fixed"])[
        "evaluators"
    ]["fixed"]

    assert summary["applicable_denominator"] == 4
    assert summary["pass_rate"] == 0.75
    assert summary["fail_rate"] == 0.25
    assert summary["exclusions"]["not_applicable"] == 1
    assert summary["exclusions"]["insufficient_evidence"] == 0
    assert summary["exclusions"]["missing_results"] == 0


def test_summary_reports_missing_results_and_null_rate() -> None:
    summary = summarize_results([], conversation_count=2, evaluator_ids=["fixed"])["evaluators"][
        "fixed"
    ]

    assert summary["applicable_denominator"] == 0
    assert summary["pass_rate"] is None
    assert summary["exclusions"]["missing_results"] == 2
