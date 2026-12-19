"""Immutable internal models shared by the loader and evaluator engine."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any, Protocol


class EvaluationStatus(StrEnum):
    """A result state that never treats missing evidence or errors as a pass."""

    PASS = "PASS"
    FAIL = "FAIL"
    NOT_APPLICABLE = "NOT_APPLICABLE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    ERROR = "ERROR"


@dataclass(frozen=True)
class EvidenceRef:
    """A minimized pointer to evidence in a conversation trace."""

    reason_code: str
    message_index: int | None = None
    tool_call_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        reference: dict[str, Any] = {"reason_code": self.reason_code}
        if self.message_index is not None:
            reference["message_index"] = self.message_index
        if self.tool_call_id is not None:
            reference["tool_call_id"] = self.tool_call_id
        return reference


@dataclass(frozen=True)
class ToolCall:
    call_id: str
    name: str
    arguments: Mapping[str, Any]
    message_index: int


@dataclass(frozen=True)
class ToolResult:
    call_id: str
    name: str
    content: Mapping[str, Any]
    message_index: int


@dataclass(frozen=True)
class ToolLink:
    call: ToolCall
    result: ToolResult


@dataclass(frozen=True)
class ToolLinkIssue:
    reason_code: str
    message_index: int
    tool_call_id: str | None = None


@dataclass(frozen=True)
class Message:
    index: int
    role: str
    content: Any
    timestamp: datetime
    raw: Mapping[str, Any]
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None
    name: str | None = None


@dataclass(frozen=True)
class Conversation:
    conversation_id: str
    channel: str
    bot_version: str
    end_reason: str
    started_at: datetime
    ended_at: datetime
    messages: tuple[Message, ...]
    tool_calls: tuple[ToolCall, ...]
    tool_results: tuple[ToolResult, ...]
    tool_links: Mapping[str, ToolLink]
    tool_link_issues: tuple[ToolLinkIssue, ...]
    timestamp_order_issues: tuple[int, ...]
    raw: Mapping[str, Any]

    def tool_result_for(self, call_id: str) -> ToolResult | None:
        """Return the uniquely linked result for a call, if one exists."""

        link = self.tool_links.get(call_id)
        return link.result if link is not None else None


@dataclass(frozen=True)
class EvaluationResult:
    conversation_id: str
    evaluator_id: str
    evaluator_version: str
    status: EvaluationStatus
    severity: str | None = None
    reason_codes: tuple[str, ...] = ()
    evidence_refs: tuple[EvidenceRef, ...] = ()
    model_metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "conversation_id": self.conversation_id,
            "evaluator_id": self.evaluator_id,
            "evaluator_version": self.evaluator_version,
            "status": self.status.value,
            "severity": self.severity,
            "reason_codes": list(self.reason_codes),
            "evidence_refs": [reference.to_dict() for reference in self.evidence_refs],
            "model_metadata": dict(self.model_metadata),
        }


class Evaluator(Protocol):
    """Protocol for deterministic or model-assisted conversation evaluators."""

    evaluator_id: str
    version: str
    severity: str | None

    def evaluate(self, conversation: Conversation) -> EvaluationResult:
        """Evaluate one normalized conversation without mutating it."""
