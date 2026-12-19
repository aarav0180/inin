"""Free-provider configuration and credential handling tests."""

import pytest

from shopease_eval.judge_config import (
    JudgeConfig,
    JudgeConfigurationError,
    Provider,
)


def test_loads_provider_key_and_keeps_it_out_of_repr(tmp_path, monkeypatch) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "GROQ_API_KEY=synthetic-secret\nGROQ_MODEL_ID=openai/gpt-oss-20b\n",
        encoding="utf-8",
    )
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("GROQ_MODEL_ID", raising=False)
    monkeypatch.delenv("JUDGE_PROVIDER", raising=False)

    config = JudgeConfig.from_env(provider="groq", env_path=env_file)

    assert config.provider is Provider.GROQ
    assert config.model_id == "openai/gpt-oss-20b"
    assert "synthetic-secret" not in repr(config)


def test_rejects_non_free_model_ids(monkeypatch) -> None:
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-secret")
    with pytest.raises(JudgeConfigurationError):
        JudgeConfig.from_env(provider="groq", model_id="paid/model")

    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-secret")
    with pytest.raises(JudgeConfigurationError):
        JudgeConfig.from_env(provider="openrouter", model_id="provider/model")


def test_accepts_openrouter_free_ids(monkeypatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "synthetic-secret")
    config = JudgeConfig.from_env(provider="openrouter", model_id="provider/model:free")
    assert config.model_id == "provider/model:free"
