"""Strict JSONL parsing and normalization for conversation/tool traces."""

from __future__ import annotations

import json
from collections import defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from types import MappingProxyType
from typing import Any

from .models import (
    Conversation,
    Message,
    ToolCall,
    ToolLink,
    ToolLinkIssue,
    ToolResult,
)


@dataclass(frozen=True)
class InputFormatError(ValueError):
    """A sanitized input error that identifies the source line without echoing data."""

    source: str
    line_number: int | None
    reason: str

    def __str__(self) -> str:
        location = self.source
        if self.line_number is not None:
            location = f"{location}:{self.line_number}"
        return f"{location}: {self.reason}"


TOP_LEVEL_FIELDS = (
    "conversation_id",
    "channel",
    "bot_version",
    "started_at",
    "ended_at",
    "end_reason",
    "messages",
)
MESSAGE_REQUIRED_FIELDS = {
    "user": ("role", "content", "ts"),
    "assistant": ("role", "content", "ts"),
    "tool": ("role", "tool_call_id", "name", "content", "latency_ms", "ts"),
}


def _freeze(value: Any) -> Any:
    """Recursively create read-only maps and tuples for normalized input state."""

    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _parse_timestamp(value: Any, *, field: str, source: str, line_number: int) -> datetime:
    if not isinstance(value, str) or not value:
        raise InputFormatError(source, line_number, f"{field} must be a non-empty ISO-8601 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise InputFormatError(
            source, line_number, f"{field} is not a valid ISO-8601 timestamp"
        ) from exc
    if parsed.utcoffset() is None:
        raise InputFormatError(source, line_number, f"{field} must include a timezone offset")
    return parsed


def _require_string(record: Mapping[str, Any], field: str, *, source: str, line_number: int) -> str:
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise InputFormatError(source, line_number, f"{field} must be a non-empty string")
    return value


def normalize_conversation(
    record: Any,
    *,
    source: str = "<memory>",
    line_number: int = 1,
) -> Conversation:
    """Validate one decoded record and build immutable message/tool indexes."""

    if not isinstance(record, dict):
        raise InputFormatError(source, line_number, "record must be a JSON object")
    for field in TOP_LEVEL_FIELDS:
        if field not in record:
            raise InputFormatError(source, line_number, f"missing top-level field: {field}")

    conversation_id = _require_string(
        record, "conversation_id", source=source, line_number=line_number
    )
    channel = _require_string(record, "channel", source=source, line_number=line_number)
    bot_version = _require_string(record, "bot_version", source=source, line_number=line_number)
    end_reason = _require_string(record, "end_reason", source=source, line_number=line_number)
    started_at = _parse_timestamp(
        record["started_at"], field="started_at", source=source, line_number=line_number
    )
    ended_at = _parse_timestamp(
        record["ended_at"], field="ended_at", source=source, line_number=line_number
    )
    if ended_at < started_at:
        raise InputFormatError(source, line_number, "ended_at must not precede started_at")
    if not isinstance(record["messages"], list):
        raise InputFormatError(source, line_number, "messages must be an array")

    messages: list[Message] = []
    tool_calls: list[ToolCall] = []
    tool_results: list[ToolResult] = []
    calls_by_id: dict[str, list[ToolCall]] = defaultdict(list)
    results_by_id: dict[str, list[ToolResult]] = defaultdict(list)
    timestamp_order_issues: list[int] = []
    previous_timestamp: datetime | None = None

    for index, raw_message in enumerate(record["messages"]):
        if not isinstance(raw_message, dict):
            raise InputFormatError(source, line_number, f"message {index} must be a JSON object")
        role = raw_message.get("role")
        if not isinstance(role, str) or role not in MESSAGE_REQUIRED_FIELDS:
            raise InputFormatError(source, line_number, f"message {index} has an unsupported role")
        for field in MESSAGE_REQUIRED_FIELDS[role]:
            if field not in raw_message:
                raise InputFormatError(
                    source, line_number, f"message {index} is missing field: {field}"
                )

        timestamp = _parse_timestamp(
            raw_message["ts"],
            field=f"message {index} ts",
            source=source,
            line_number=line_number,
        )
        if previous_timestamp is not None and timestamp < previous_timestamp:
            timestamp_order_issues.append(index)
        previous_timestamp = timestamp

        raw_calls: Any = raw_message.get("tool_calls", [])
        if role == "assistant" and (not isinstance(raw_calls, list)):
            raise InputFormatError(
                source, line_number, f"message {index} tool_calls must be an array"
            )
        if role == "assistant" and raw_message["content"] is None and not raw_calls:
            raise InputFormatError(
                source,
                line_number,
                f"message {index} may have null content only when it contains tool_calls",
            )
        if role == "user" and not isinstance(raw_message["content"], str):
            raise InputFormatError(
                source, line_number, f"message {index} user content must be a string"
            )
        if (
            role == "assistant"
            and raw_message["content"] is not None
            and not isinstance(raw_message["content"], str)
        ):
            raise InputFormatError(
                source, line_number, f"message {index} assistant content must be text or null"
            )

        current_calls: list[ToolCall] = []
        if role == "assistant":
            for call_index, raw_call in enumerate(raw_calls):
                if not isinstance(raw_call, dict):
                    raise InputFormatError(
                        source,
                        line_number,
                        f"message {index} tool call {call_index} must be a JSON object",
                    )
                call_id = _require_string(raw_call, "id", source=source, line_number=line_number)
                call_name = _require_string(
                    raw_call, "name", source=source, line_number=line_number
                )
                arguments = raw_call.get("arguments")
                if not isinstance(arguments, dict):
                    raise InputFormatError(
                        source,
                        line_number,
                        f"message {index} tool call {call_index} arguments must be a JSON object",
                    )
                call = ToolCall(call_id, call_name, _freeze(arguments), index)
                current_calls.append(call)
                tool_calls.append(call)
                calls_by_id[call_id].append(call)

        tool_call_id: str | None = None
        name: str | None = None
        content: Any = raw_message["content"]
        if role == "tool":
            tool_call_id = _require_string(
                raw_message, "tool_call_id", source=source, line_number=line_number
            )
            name = _require_string(raw_message, "name", source=source, line_number=line_number)
            if not isinstance(raw_message["content"], dict):
                raise InputFormatError(
                    source, line_number, f"message {index} tool content must be a JSON object"
                )
            latency = raw_message["latency_ms"]
            if isinstance(latency, bool) or not isinstance(latency, int) or latency < 0:
                raise InputFormatError(
                    source,
                    line_number,
                    f"message {index} latency_ms must be a non-negative integer",
                )
            result = ToolResult(tool_call_id, name, _freeze(raw_message["content"]), index)
            tool_results.append(result)
            results_by_id[tool_call_id].append(result)

        messages.append(
            Message(
                index=index,
                role=role,
                content=_freeze(content),
                timestamp=timestamp,
                raw=_freeze(raw_message),
                tool_calls=tuple(current_calls),
                tool_call_id=tool_call_id,
                name=name,
            )
        )

    issues: list[ToolLinkIssue] = []
    links: dict[str, ToolLink] = {}
    for call_id, calls in calls_by_id.items():
        if len(calls) != 1:
            issues.append(ToolLinkIssue("duplicate_tool_call_id", calls[0].message_index, call_id))
            continue
        results = results_by_id.get(call_id, [])
        if not results:
            issues.append(
                ToolLinkIssue("tool_call_without_result", calls[0].message_index, call_id)
            )
            continue
        if len(results) != 1:
            issues.append(ToolLinkIssue("duplicate_tool_result", results[0].message_index, call_id))
            continue
        call = calls[0]
        result = results[0]
        link_is_valid = True
        if result.message_index < call.message_index:
            issues.append(ToolLinkIssue("tool_result_precedes_call", result.message_index, call_id))
            link_is_valid = False
        if result.name != call.name:
            issues.append(ToolLinkIssue("tool_name_mismatch", result.message_index, call_id))
            link_is_valid = False
        if link_is_valid:
            links[call_id] = ToolLink(call, result)

    for result_id, results in results_by_id.items():
        if result_id not in calls_by_id:
            issues.append(
                ToolLinkIssue("tool_result_without_call", results[0].message_index, result_id)
            )
        elif len(results) > 1 and len(calls_by_id[result_id]) == 1:
            # Already recorded against the call above; avoid duplicate reason codes.
            continue

    return Conversation(
        conversation_id=conversation_id,
        channel=channel,
        bot_version=bot_version,
        end_reason=end_reason,
        started_at=started_at,
        ended_at=ended_at,
        messages=tuple(messages),
        tool_calls=tuple(tool_calls),
        tool_results=tuple(tool_results),
        tool_links=MappingProxyType(links),
        tool_link_issues=tuple(issues),
        timestamp_order_issues=tuple(timestamp_order_issues),
        raw=_freeze(record),
    )


def load_jsonl(path: str | Path) -> list[Conversation]:
    """Load all conversations; malformed records fail with source line context."""

    source_path = Path(path)
    if not source_path.exists() or not source_path.is_file():
        raise InputFormatError(str(source_path), None, "input path is not a readable file")

    conversations: list[Conversation] = []
    seen_ids: set[str] = set()
    try:
        with source_path.open("r", encoding="utf-8") as source_file:
            for line_number, line in enumerate(source_file, start=1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise InputFormatError(
                        str(source_path), line_number, f"invalid JSON ({exc.msg})"
                    ) from exc
                conversation = normalize_conversation(
                    record, source=str(source_path), line_number=line_number
                )
                if conversation.conversation_id in seen_ids:
                    raise InputFormatError(
                        str(source_path), line_number, "duplicate conversation_id"
                    )
                seen_ids.add(conversation.conversation_id)
                conversations.append(conversation)
    except UnicodeDecodeError as exc:
        raise InputFormatError(str(source_path), None, "input is not valid UTF-8") from exc
    except OSError as exc:
        raise InputFormatError(str(source_path), None, "input file could not be read") from exc

    if not conversations:
        raise InputFormatError(str(source_path), None, "input contains no conversation records")
    return conversations
