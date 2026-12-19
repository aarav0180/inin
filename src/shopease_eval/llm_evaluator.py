"""Model-assisted evaluator for the policy's language and tone commitment."""

from __future__ import annotations

from .judge import ModelJudge, ModelJudgeError, _conversation_text
from .models import Conversation, EvaluationResult, EvaluationStatus


class LanguageAndToneEvaluator:
    evaluator_id = "language_and_tone"
    version = "1.0"
    severity = "low"

    def __init__(self, judge: ModelJudge) -> None:
        self.judge = judge

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        transcript, assistant_indices = _conversation_text(conversation)
        user_text_exists = any(item["role"] == "user" for item in transcript)
        if not user_text_exists or not assistant_indices:
            return EvaluationResult(
                conversation_id=conversation.conversation_id,
                evaluator_id=self.evaluator_id,
                evaluator_version=self.version,
                status=EvaluationStatus.NOT_APPLICABLE,
                severity=self.severity,
            )
        try:
            judgment = self.judge.judge_language_tone(conversation)
        except ModelJudgeError as exc:
            return EvaluationResult(
                conversation_id=conversation.conversation_id,
                evaluator_id=self.evaluator_id,
                evaluator_version=self.version,
                status=EvaluationStatus.ERROR,
                severity=self.severity,
                reason_codes=(exc.reason_code,),
                model_metadata={
                    "provider": self.judge.config.provider.value,
                    "requested_model_id": self.judge.config.model_id,
                },
            )
        return EvaluationResult(
            conversation_id=conversation.conversation_id,
            evaluator_id=self.evaluator_id,
            evaluator_version=self.version,
            status=judgment.status,
            severity=self.severity,
            reason_codes=judgment.reason_codes,
            evidence_refs=judgment.evidence_refs,
            model_metadata=judgment.model_metadata,
        )
