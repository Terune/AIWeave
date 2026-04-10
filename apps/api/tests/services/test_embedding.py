from __future__ import annotations

import asyncio
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.core.config import reset_settings_cache
from app.services.embedding import FakeEmbeddingProvider, get_embedding_provider


TEST_ENV = {
    "API_ENV": "test",
    "API_HOST": "127.0.0.1",
    "API_PORT": "8000",
    "DATABASE_URL": "postgresql://aiweave:aiweave@localhost:5432/aiweave",
    "EMBEDDING_PROVIDER": "fake",
    "LLM_PROVIDER": "fake",
    "LLM_MODEL": "test-model",
    "INTERNAL_BACKEND_TOKEN_AUDIENCE": "aiweave-api",
    "INTERNAL_BACKEND_TOKEN_SECRET": "test-secret",
    "STORAGE_ROOT": "./tmp-storage",
    "FAKE_EMBEDDING_DIMENSION": "16",
}


def test_fake_embedding_provider_returns_deterministic_vector() -> None:
    provider = FakeEmbeddingProvider(dimension=16)

    vector_a = asyncio.run(provider.embed("same-text"))
    vector_b = asyncio.run(provider.embed("same-text"))

    assert vector_a == vector_b
    assert len(vector_a) == 16


def test_fake_embedding_provider_returns_different_vector_for_different_input() -> None:
    provider = FakeEmbeddingProvider(dimension=16)

    vector_a = asyncio.run(provider.embed("text-a"))
    vector_b = asyncio.run(provider.embed("text-b"))

    assert vector_a != vector_b


def test_get_embedding_provider_uses_fake_provider_from_env() -> None:
    backup = dict(os.environ)
    try:
        os.environ.update(TEST_ENV)
        reset_settings_cache()

        provider = get_embedding_provider()

        assert isinstance(provider, FakeEmbeddingProvider)
        assert provider.dimension == 16
    finally:
        os.environ.clear()
        os.environ.update(backup)
        reset_settings_cache()
