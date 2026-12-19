"""Provider-neutral evaluator execution and result aggregation."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Sequence

from .models import (
    Conversation,
    EvaluationResult,
    EvaluationStatus,
    Evaluator,
)


def run_evaluators(
    conversations: Sequence[Conversation], evaluators: Sequence[Evaluator]
) -> list[EvaluationResult]:
    """Run every evaluator for every conversation, converting failures to ERROR."""

    evaluator_ids = [evaluator.evaluator_id for evaluator in evaluators]
    if len(evaluator_ids) != len(set(evaluator_ids)):
        raise ValueError("evaluator IDs must be unique")

    results: list[EvaluationResult] = []
    for conversation in conversations:
        for evaluator in evaluators:
            try:
                result = evaluator.evaluate(conversation)
                if not isinstance(result, EvaluationResult):
                    raise TypeError("evaluator returned an unsupported result")
                if (
                    result.conversation_id != conversation.conversation_id
                    or result.evaluator_id != evaluator.evaluator_id
                    or result.evaluator_version != evaluator.version
                ):
                    raise ValueError("evaluator result identity does not match its input")
            except Exception:
                result = EvaluationResult(
                    conversation_id=conversation.conversation_id,
                    evaluator_id=evaluator.evaluator_id,
                    evaluator_version=evaluator.version,
                    status=EvaluationStatus.ERROR,
                    severity=evaluator.severity,
                    reason_codes=("evaluator_error",),
                )
            results.append(result)
    return results


def _rate(numerator: int, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def summarize_results(
    results: Iterable[EvaluationResult],
    *,
    conversation_count: int,
    evaluator_ids: Sequence[str],
) -> dict:
    """Summarize outcome counts/rates with explicit denominators and exclusions."""

    if conversation_count < 0:
        raise ValueError("conversation_count must be non-negative")
    if len(evaluator_ids) != len(set(evaluator_ids)):
        raise ValueError("evaluator IDs must be unique")

    grouped: dict[str, list[EvaluationResult]] = defaultdict(list)
    seen_pairs: set[tuple[str, str]] = set()
    for result in results:
        if result.evaluator_id not in evaluator_ids:
            raise ValueError("result references an unknown evaluator")
        pair = (result.evaluator_id, result.conversation_id)
        if pair in seen_pairs:
            raise ValueError("duplicate result for evaluator and conversation")
        seen_pairs.add(pair)
        grouped[result.evaluator_id].append(result)

    all_statuses = [status.value for status in EvaluationStatus]
    by_evaluator: dict[str, dict] = {}
    overall_counts: Counter[str] = Counter()
    expected_count = conversation_count * len(evaluator_ids)

    for evaluator_id in evaluator_ids:
        evaluator_results = grouped[evaluator_id]
        counts = Counter(result.status.value for result in evaluator_results)
        overall_counts.update(counts)
        applicable_denominator = (
            counts[EvaluationStatus.PASS.value] + counts[EvaluationStatus.FAIL.value]
        )
        by_evaluator[evaluator_id] = {
            "result_count": len(evaluator_results),
            "expected_result_count": conversation_count,
            "status_counts": {status: counts[status] for status in all_statuses},
            "applicable_denominator": applicable_denominator,
            "pass_rate": _rate(counts[EvaluationStatus.PASS.value], applicable_denominator),
            "fail_rate": _rate(counts[EvaluationStatus.FAIL.value], applicable_denominator),
            "exclusions": {
                "not_applicable": counts[EvaluationStatus.NOT_APPLICABLE.value],
                "insufficient_evidence": counts[EvaluationStatus.INSUFFICIENT_EVIDENCE.value],
                "error": counts[EvaluationStatus.ERROR.value],
                "missing_results": max(0, conversation_count - len(evaluator_results)),
            },
        }

    return {
        "conversation_count": conversation_count,
        "evaluator_count": len(evaluator_ids),
        "expected_result_count": expected_count,
        "result_count": len(seen_pairs),
        "missing_result_count": max(0, expected_count - len(seen_pairs)),
        "unexpected_result_count": max(0, len(seen_pairs) - expected_count),
        "status_counts": {status: overall_counts[status] for status in all_statuses},
        "evaluators": by_evaluator,
    }
