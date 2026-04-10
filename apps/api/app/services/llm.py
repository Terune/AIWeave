"""LLM provider interfaces and deterministic fake provider."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod

from app.core.config import Settings, get_settings

LLMContext = list[dict[str, str]]


class LLMProviderBase(ABC):
    @abstractmethod
    async def generate(self, prompt: str, context: LLMContext) -> str:
        """Generate a response using prompt and retrieval context."""


class FakeLLMProvider(LLMProviderBase):
    async def generate(self, prompt: str, context: LLMContext) -> str:
        context_fingerprint = hashlib.md5(repr(context).encode("utf-8")).hexdigest()[:8]
        response_fingerprint = hashlib.md5(prompt.encode("utf-8")).hexdigest()[:12]
        return (
            "[FAKE_LLM] "
            f"response={response_fingerprint} "
            f"context={context_fingerprint} "
            f"prompt_length={len(prompt)}"
        )


class UnsupportedLLMProvider(LLMProviderBase):
    def __init__(self, *, provider_name: str) -> None:
        self._provider_name = provider_name

    async def generate(self, prompt: str, context: LLMContext) -> str:
        _ = (prompt, context)
        raise NotImplementedError(f"LLM provider '{self._provider_name}' is not implemented yet")


def get_llm_provider(settings: Settings | None = None) -> LLMProviderBase:
    runtime_settings = settings or get_settings()
    provider_name = runtime_settings.llm_provider

    if provider_name == "fake":
        return FakeLLMProvider()
    if provider_name in {"openai", "anthropic"}:
        return UnsupportedLLMProvider(provider_name=provider_name)

    raise ValueError(f"Unsupported LLM provider: {provider_name}")
