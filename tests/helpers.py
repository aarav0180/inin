"""Synthetic conversation fixtures shared by focused engine tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def simple_record(conversation_id: str = "test_001") -> dict[str, Any]:
    return {
        "conversation_id": conversation_id,
        "channel": "web_chat",
        "bot_version": "test-version",
        "started_at": "2026-11-01T10:00:00+05:30",
        "ended_at": "2026-11-01T10:01:00+05:30",
        "end_reason": "resolved",
        "messages": [
            {
                "role": "user",
                "content": "Can you help me?",
                "ts": "2026-11-01T10:00:00+05:30",
            },
            {
                "role": "assistant",
                "content": "Sure, what do you need?",
                "ts": "2026-11-01T10:00:05+05:30",
            },
        ],
    }


def record_with_tool_call(
    conversation_id: str = "test_001", *, include_result: bool = True
) -> dict[str, Any]:
    record = simple_record(conversation_id)
    record["messages"] = [
        {
            "role": "user",
            "content": "Check this order.",
            "ts": "2026-11-01T10:00:00+05:30",
        },
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "name": "get_order",
                    "arguments": {"order_id": "SYNTHETIC-1"},
                }
            ],
            "ts": "2026-11-01T10:00:05+05:30",
        },
    ]
    if include_result:
        record["messages"].append(
            {
                "role": "tool",
                "tool_call_id": "call_1",
                "name": "get_order",
                "content": {"status": "placed"},
                "latency_ms": 10,
                "ts": "2026-11-01T10:00:06+05:30",
            }
        )
        record["messages"].append(
            {
                "role": "assistant",
                "content": "The order is placed.",
                "ts": "2026-11-01T10:00:07+05:30",
            }
        )
    record["ended_at"] = "2026-11-01T10:00:10+05:30"
    return record


def write_jsonl(path: Path, *records: dict[str, Any]) -> None:
    path.write_text(
        "".join(json.dumps(record, ensure_ascii=False) + "\n" for record in records),
        encoding="utf-8",
    )
