"""Embedding provider interfaces and deterministic fake provider."""

from __future__ import annotations

import hashlib
from abc import ABC, abstractmethod

from app.core.config import Settings, get_settings


class EmbeddingProviderBase(ABC):
    @abstractmethod
    async def embed(self, text: str) -> list[float]:
        """Generate an embedding vector for input text."""


class FakeEmbeddingProvider(EmbeddingProviderBase):
    def __init__(self, *, dimension: int = 384) -> None:
        if dimension <= 0:
            raise ValueError("Embedding dimension must be a positive integer")
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    async def embed(self, text: str) -> list[float]:
        vector: list[float] = []
        chunk_index = 0

        while len(vector) < self._dimension:
            digest = hashlib.md5(f"{text}:{chunk_index}".encode("utf-8")).digest()
            for byte in digest:
                vector.append((byte / 255.0) * 2.0 - 1.0)
                if len(vector) == self._dimension:
                    break
            chunk_index += 1

        return vector


class UnsupportedEmbeddingProvider(EmbeddingProviderBase):
    def __init__(self, *, provider_name: str) -> None:
        self._provider_name = provider_name

    async def embed(self, text: str) -> list[float]:
        _ = text
        raise NotImplementedError(f"Embedding provider '{self._provider_name}' is not implemented yet")


def get_embedding_provider(settings: Settings | None = None) -> EmbeddingProviderBase:
    runtime_settings = settings or get_settings()
    provider_name = runtime_settings.embedding_provider

    if provider_name == "fake":
        return FakeEmbeddingProvider(dimension=runtime_settings.fake_embedding_dimension)
    if provider_name in {"openai", "cohere"}:
        return UnsupportedEmbeddingProvider(provider_name=provider_name)

    raise ValueError(f"Unsupported embedding provider: {provider_name}")
