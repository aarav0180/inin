"""Data-quality diagnostics that protect policy scores from incomplete traces."""

from .models import (
    Conversation,
    EvaluationResult,
    EvaluationStatus,
    EvidenceRef,
)


class TraceIntegrityEvaluator:
    """Report whether message timestamps and tool-call/result links are complete."""

    evaluator_id = "trace_integrity"
    version = "1.0"
    severity = "medium"

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        has_tool_events = bool(conversation.tool_calls or conversation.tool_results)
        has_timestamp_issues = bool(conversation.timestamp_order_issues)
        if not has_tool_events and not has_timestamp_issues:
            return EvaluationResult(
                conversation_id=conversation.conversation_id,
                evaluator_id=self.evaluator_id,
                evaluator_version=self.version,
                status=EvaluationStatus.NOT_APPLICABLE,
            )

        evidence = [
            EvidenceRef(
                reason_code=issue.reason_code,
                message_index=issue.message_index,
                tool_call_id=issue.tool_call_id,
            )
            for issue in conversation.tool_link_issues
        ]
        evidence.extend(
            EvidenceRef(
                reason_code="message_timestamp_out_of_order",
                message_index=message_index,
            )
            for message_index in conversation.timestamp_order_issues
        )
        reason_codes = tuple(dict.fromkeys(item.reason_code for item in evidence))
        status = EvaluationStatus.INSUFFICIENT_EVIDENCE if evidence else EvaluationStatus.PASS
        return EvaluationResult(
            conversation_id=conversation.conversation_id,
            evaluator_id=self.evaluator_id,
            evaluator_version=self.version,
            status=status,
            severity=self.severity,
            reason_codes=reason_codes,
            evidence_refs=tuple(evidence),
        )
