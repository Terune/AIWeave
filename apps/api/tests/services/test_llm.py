from __future__ import annotations

import asyncio
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from app.core.config import reset_settings_cache
from app.services.llm import FakeLLMProvider, get_llm_provider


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
}


def test_fake_llm_provider_returns_deterministic_response() -> None:
    provider = FakeLLMProvider()
    context = [{"chunk_id": "1", "content": "alpha"}]

    response_a = asyncio.run(provider.generate("What is alpha?", context))
    response_b = asyncio.run(provider.generate("What is alpha?", context))

    assert response_a == response_b


def test_fake_llm_provider_response_changes_with_prompt() -> None:
    provider = FakeLLMProvider()
    context = [{"chunk_id": "1", "content": "alpha"}]

    response_a = asyncio.run(provider.generate("prompt-a", context))
    response_b = asyncio.run(provider.generate("prompt-b", context))

    assert response_a != response_b


def test_get_llm_provider_uses_fake_provider_from_env() -> None:
    backup = dict(os.environ)
    try:
        os.environ.update(TEST_ENV)
        reset_settings_cache()

        provider = get_llm_provider()

        assert isinstance(provider, FakeLLMProvider)
    finally:
        os.environ.clear()
        os.environ.update(backup)
        reset_settings_cache()
