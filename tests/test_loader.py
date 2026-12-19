"""Focused tests for JSONL validation, normalization, and event linking."""

import pytest

from shopease_eval.diagnostics import TraceIntegrityEvaluator
from shopease_eval.loader import InputFormatError, load_jsonl, normalize_conversation

from .helpers import record_with_tool_call, simple_record, write_jsonl


def test_loads_conversation_and_links_tool_events(tmp_path) -> None:
    source = tmp_path / "input.jsonl"
    original = record_with_tool_call()
    write_jsonl(source, original)

    conversation = load_jsonl(source)[0]

    assert conversation.conversation_id == "test_001"
    assert len(conversation.messages) == 4
    assert conversation.tool_result_for("call_1") is not None
    assert conversation.tool_link_issues == ()
    assert original["messages"][1]["content"] is None
    with pytest.raises(TypeError):
        conversation.raw["channel"] = "modified"


def test_unmatched_tool_call_is_insufficient_evidence(tmp_path) -> None:
    source = tmp_path / "input.jsonl"
    write_jsonl(source, record_with_tool_call(include_result=False))
    conversation = load_jsonl(source)[0]

    result = TraceIntegrityEvaluator().evaluate(conversation)

    assert result.status.value == "INSUFFICIENT_EVIDENCE"
    assert result.reason_codes == ("tool_call_without_result",)
    assert result.evidence_refs[0].tool_call_id == "call_1"


def test_invalid_json_fails_with_line_number_without_echoing_record(tmp_path) -> None:
    source = tmp_path / "input.jsonl"
    source.write_text("\n{private text that is not json\n", encoding="utf-8")

    with pytest.raises(InputFormatError) as error:
        load_jsonl(source)

    assert error.value.line_number == 2
    assert "private text" not in str(error.value)


def test_missing_timezone_is_rejected(tmp_path) -> None:
    record = simple_record()
    record["started_at"] = "2026-11-01T10:00:00"

    with pytest.raises(InputFormatError, match="timezone offset"):
        normalize_conversation(record)


def test_duplicate_conversation_id_is_rejected(tmp_path) -> None:
    source = tmp_path / "input.jsonl"
    write_jsonl(source, simple_record(), simple_record())

    with pytest.raises(InputFormatError, match="duplicate conversation_id"):
        load_jsonl(source)


def test_orphan_tool_result_is_not_silently_linked() -> None:
    record = record_with_tool_call()
    record["messages"][1]["tool_calls"] = []
    record["messages"][1]["content"] = "Lookup was not requested."
    conversation = normalize_conversation(record)

    assert conversation.tool_result_for("call_1") is None
    assert "tool_result_without_call" in {
        issue.reason_code for issue in conversation.tool_link_issues
    }


def test_mismatched_tool_name_is_not_exposed_as_a_valid_link() -> None:
    record = record_with_tool_call()
    record["messages"][2]["name"] = "cancel_order"

    conversation = normalize_conversation(record)

    assert conversation.tool_result_for("call_1") is None
    assert "tool_name_mismatch" in {issue.reason_code for issue in conversation.tool_link_issues}
