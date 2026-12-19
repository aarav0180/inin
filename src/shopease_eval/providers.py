"""Thin, injectable Groq and OpenRouter chat-completion adapters."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Protocol

from .judge_config import JudgeConfig, JudgeConfigurationError, Provider


@dataclass(frozen=True)
class ProviderResponse:
    content: str | None
    served_model_id: str | None
    request_id: str | None
    usage: dict[str, int]


class CompletionTransport(Protocol):
    provider: Provider

    def complete(self, messages: Sequence[dict[str, str]], *, model_id: str) -> ProviderResponse:
        """Send one request without implicit retry or model fallback."""


def _response_from_sdk(response: Any) -> ProviderResponse:
    choice = response.choices[0]
    content = choice.message.content
    usage_obj = getattr(response, "usage", None)
    usage: dict[str, int] = {}
    if usage_obj is not None:
        input_tokens = getattr(usage_obj, "prompt_tokens", None)
        output_tokens = getattr(usage_obj, "completion_tokens", None)
        if isinstance(input_tokens, int):
            usage["input_tokens"] = input_tokens
        if isinstance(output_tokens, int):
            usage["output_tokens"] = output_tokens
    return ProviderResponse(
        content=content if isinstance(content, str) else None,
        served_model_id=getattr(response, "model", None),
        request_id=getattr(response, "id", None),
        usage=usage,
    )


class GroqTransport:
    provider = Provider.GROQ

    def __init__(self, config: JudgeConfig, client: Any | None = None) -> None:
        if client is None:
            try:
                from groq import Groq
            except ImportError as exc:
                raise JudgeConfigurationError(
                    "Install the optional Groq SDK with `pip install -e .[llm]`."
                ) from exc
            client = Groq(
                api_key=config.api_key,
                timeout=config.timeout_seconds,
                max_retries=0,
            )
        self._client = client

    def complete(self, messages: Sequence[dict[str, str]], *, model_id: str) -> ProviderResponse:
        response = self._client.chat.completions.create(
            model=model_id,
            messages=list(messages),
            temperature=0,
            max_tokens=400,
        )
        return _response_from_sdk(response)


class OpenRouterTransport:
    provider = Provider.OPENROUTER
    base_url = "https://openrouter.ai/api/v1"

    def __init__(self, config: JudgeConfig, client: Any | None = None) -> None:
        if client is None:
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise JudgeConfigurationError(
                    "Install the optional OpenRouter SDK with `pip install -e .[llm]`."
                ) from exc
            client = OpenAI(
                api_key=config.api_key,
                base_url=self.base_url,
                timeout=config.timeout_seconds,
                max_retries=0,
            )
        self._client = client

    def complete(self, messages: Sequence[dict[str, str]], *, model_id: str) -> ProviderResponse:
        response = self._client.chat.completions.create(
            model=model_id,
            messages=list(messages),
            temperature=0,
            max_tokens=400,
        )
        return _response_from_sdk(response)


def create_transport(config: JudgeConfig) -> CompletionTransport:
    if config.provider is Provider.GROQ:
        return GroqTransport(config)
    if config.provider is Provider.OPENROUTER:
        return OpenRouterTransport(config)
    raise ValueError("unsupported model provider")
