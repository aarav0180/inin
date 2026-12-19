"""Mocked model-judge tests; these tests never call hosted APIs."""

import json

import pytest

from shopease_eval.judge import ModelJudge, ModelJudgeError
from shopease_eval.judge_cache import JudgeCache
from shopease_eval.judge_config import JudgeConfig, Provider
from shopease_eval.loader import load_jsonl
from shopease_eval.providers import ProviderResponse

from .helpers import simple_record, write_jsonl


class FakeTransport:
    def __init__(self, response=None, error=None):
        self.response = response
        self.error = error
        self.calls = []

    def complete(self, messages, *, model_id):
        self.calls.append((messages, model_id))
        if self.error:
            raise self.error
        return self.response


def _conversation(tmp_path, *, content=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    record = simple_record()
    if content:
        record["messages"][0]["content"] = content
    path = tmp_path / "input.jsonl"
    write_jsonl(path, record)
    return load_jsonl(path)[0]


def _judge(tmp_path, transport, budget=40):
    config = JudgeConfig(Provider.GROQ, "openai/gpt-oss-20b", "test-key")
    return ModelJudge(config, JudgeCache(tmp_path / "cache.sqlite3"), transport, budget)


def test_validates_and_caches_result_without_resending(tmp_path):
    response = ProviderResponse(
        json.dumps({"status": "PASS", "reason_codes": [], "evidence_refs": []}),
        "openai/gpt-oss-20b",
        "request-1",
        {"input_tokens": 5},
    )
    transport = FakeTransport(response)
    judge = _judge(tmp_path, transport)
    conversation = _conversation(tmp_path)

    first = judge.judge_language_tone(conversation)
    second = judge.judge_language_tone(conversation)

    assert first.status.value == "PASS"
    assert first.model_metadata["cache_persisted"] is True
    assert second.model_metadata["cache_hit"] is True
    assert len(transport.calls) == 1


def test_redacts_personal_data_before_request(tmp_path):
    record = simple_record()
    record["messages"][0]["content"] = "Contact user@example.test or 9876543210; order AB1234567890"
    path = tmp_path / "private.jsonl"
    write_jsonl(path, record)
    conversation = load_jsonl(path)[0]
    transport = FakeTransport(
        ProviderResponse('{"status":"PASS","reason_codes":[],"evidence_refs":[]}', None, None, {})
    )

    _judge(tmp_path, transport).judge_language_tone(conversation)

    sent_text = json.dumps(transport.calls[0][0])
    assert "user@example.test" not in sent_text
    assert "9876543210" not in sent_text
    assert "AB1234567890" not in sent_text


def test_rejects_malformed_output_and_maps_rate_limit(tmp_path):
    malformed = _judge(
        tmp_path,
        FakeTransport(ProviderResponse("not json", None, None, {})),
    )
    with pytest.raises(ModelJudgeError, match="invalid_model_output"):
        malformed.judge_language_tone(_conversation(tmp_path))

    class RateLimited(Exception):
        status_code = 429

    rate_limited = _judge(tmp_path / "other", FakeTransport(error=RateLimited()))
    with pytest.raises(ModelJudgeError, match="model_rate_limited"):
        rate_limited.judge_language_tone(_conversation(tmp_path / "other"))


def test_request_budget_persists_and_cache_hit_does_not_consume_budget(tmp_path):
    response = ProviderResponse(
        '{"status":"PASS","reason_codes":[],"evidence_refs":[]}', None, None, {}
    )
    transport = FakeTransport(response)
    judge = _judge(tmp_path, transport, budget=1)
    conversation = _conversation(tmp_path)
    judge.judge_language_tone(conversation)
    judge.judge_language_tone(conversation)

    other = _conversation(tmp_path, content="A different question")
    with pytest.raises(ModelJudgeError, match="local_request_budget_exhausted"):
        judge.judge_language_tone(other)
    assert len(transport.calls) == 1
