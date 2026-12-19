"""Configuration and free-model guards for optional hosted LLM judgments."""

from __future__ import annotations

import os
import shlex
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class Provider(StrEnum):
    GROQ = "groq"
    OPENROUTER = "openrouter"


class JudgeConfigurationError(ValueError):
    """A safe configuration error that never includes credential values."""


GROQ_FREE_CHAT_MODELS = frozenset(
    {
        "openai/gpt-oss-20b",
        "openai/gpt-oss-120b",
        "openai/gpt-oss-safeguard-20b",
        "qwen/qwen3.8-27b",
    }
)


@dataclass(frozen=True)
class JudgeConfig:
    provider: Provider
    model_id: str
    api_key: str = field(repr=False)
    timeout_seconds: float = 30.0

    @classmethod
    def from_env(
        cls,
        *,
        provider: str | None = None,
        model_id: str | None = None,
        env_path: str | Path | None = None,
    ) -> JudgeConfig:
        """Load keys from process environment or the ignored project `.env` file."""

        _load_local_env(Path(env_path) if env_path is not None else Path(".env"))
        provider_name = (provider or os.getenv("JUDGE_PROVIDER", "")).strip().lower()
        try:
            selected_provider = Provider(provider_name)
        except ValueError as exc:
            raise JudgeConfigurationError(
                "Select a provider with --provider or JUDGE_PROVIDER=groq|openrouter."
            ) from exc

        provider_key = (
            "GROQ_API_KEY" if selected_provider is Provider.GROQ else "OPENROUTER_API_KEY"
        )
        provider_model_key = (
            "GROQ_MODEL_ID" if selected_provider is Provider.GROQ else "OPENROUTER_MODEL_ID"
        )
        selected_model = (
            model_id or os.getenv(provider_model_key) or os.getenv("JUDGE_MODEL_ID", "")
        ).strip()
        if not selected_model:
            raise JudgeConfigurationError(
                f"Set --model-id, {provider_model_key}, or JUDGE_MODEL_ID."
            )
        _validate_free_model(selected_provider, selected_model)

        api_key = os.getenv(provider_key, "").strip()
        if not api_key:
            raise JudgeConfigurationError(
                f"Set {provider_key} in the local environment or ignored .env file."
            )
        return cls(
            provider=selected_provider,
            model_id=selected_model,
            api_key=api_key,
        )


def _validate_free_model(provider: Provider, model_id: str) -> None:
    if provider is Provider.GROQ and model_id not in GROQ_FREE_CHAT_MODELS:
        raise JudgeConfigurationError(
            "Groq model is not in the project's current free-chat allowlist; "
            "check tools.md and the Groq Free Plan model list."
        )
    if provider is Provider.OPENROUTER and not (
        model_id == "openrouter/free" or model_id.endswith(":free")
    ):
        raise JudgeConfigurationError(
            "OpenRouter model IDs must be a pinned :free variant or openrouter/free."
        )


def _load_local_env(path: Path) -> None:
    """Load simple KEY=value entries without overriding the process environment."""

    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        if entry.startswith("export "):
            entry = entry[7:].lstrip()
        key, separator, value = entry.partition("=")
        key = key.strip()
        if not separator or not key or not key.replace("_", "").isalnum():
            continue
        value = value.strip()
        if value[:1] in {"'", '"'}:
            try:
                value = shlex.split(value, comments=False, posix=True)[0]
            except (ValueError, IndexError):
                continue
        else:
            value = value.split(" #", maxsplit=1)[0].rstrip()
        os.environ.setdefault(key, value)
