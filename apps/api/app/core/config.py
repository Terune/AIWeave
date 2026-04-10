"""Minimal runtime config contract for API scaffold."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Literal, cast


REQUIRED_ENV_VARS = (
    "API_ENV",
    "API_HOST",
    "API_PORT",
    "DATABASE_URL",
    "LLM_MODEL",
    "INTERNAL_BACKEND_TOKEN_AUDIENCE",
    "INTERNAL_BACKEND_TOKEN_SECRET",
    "STORAGE_ROOT",
)

EmbeddingProvider = Literal["fake", "openai", "cohere"]
LLMProvider = Literal["fake", "openai", "anthropic"]


@dataclass(frozen=True)
class Settings:
    api_env: str
    api_host: str
    api_port: int
    database_url: str
    embedding_provider: EmbeddingProvider
    llm_provider: LLMProvider
    llm_model: str
    internal_backend_token_audience: str
    internal_backend_token_secret: str
    internal_backend_token_algorithm: str
    internal_backend_token_leeway_seconds: int
    storage_root: str
    fake_embedding_dimension: int = 384


def load_settings_from_env() -> Settings:
    missing = [key for key in REQUIRED_ENV_VARS if not os.getenv(key)]
    if missing:
        missing_keys = ", ".join(missing)
        raise ValueError(f"Missing required API environment variables: {missing_keys}. Copy apps/api/.env.example and set all required keys.")

    try:
        api_port = int(os.environ["API_PORT"])
    except ValueError as exc:
        raise ValueError("API_PORT must be an integer") from exc

    try:
        token_leeway_seconds = int(os.getenv("INTERNAL_BACKEND_TOKEN_LEEWAY_SECONDS", "0"))
    except ValueError as exc:
        raise ValueError("INTERNAL_BACKEND_TOKEN_LEEWAY_SECONDS must be an integer") from exc

    try:
        fake_embedding_dimension = int(os.getenv("FAKE_EMBEDDING_DIMENSION", "384"))
    except ValueError as exc:
        raise ValueError("FAKE_EMBEDDING_DIMENSION must be an integer") from exc

    if fake_embedding_dimension <= 0:
        raise ValueError("FAKE_EMBEDDING_DIMENSION must be a positive integer")

    embedding_provider = os.getenv("EMBEDDING_PROVIDER", "fake")
    if embedding_provider not in {"fake", "openai", "cohere"}:
        raise ValueError("EMBEDDING_PROVIDER must be one of: fake, openai, cohere")

    llm_provider = os.getenv("LLM_PROVIDER", "fake")
    if llm_provider not in {"fake", "openai", "anthropic"}:
        raise ValueError("LLM_PROVIDER must be one of: fake, openai, anthropic")

    return Settings(
        api_env=os.environ["API_ENV"],
        api_host=os.environ["API_HOST"],
        api_port=api_port,
        database_url=os.environ["DATABASE_URL"],
        embedding_provider=cast(EmbeddingProvider, embedding_provider),
        llm_provider=cast(LLMProvider, llm_provider),
        llm_model=os.environ["LLM_MODEL"],
        internal_backend_token_audience=os.environ["INTERNAL_BACKEND_TOKEN_AUDIENCE"],
        internal_backend_token_secret=os.environ["INTERNAL_BACKEND_TOKEN_SECRET"],
        internal_backend_token_algorithm=os.getenv("INTERNAL_BACKEND_TOKEN_ALGORITHM", "HS256"),
        internal_backend_token_leeway_seconds=token_leeway_seconds,
        storage_root=os.environ["STORAGE_ROOT"],
        fake_embedding_dimension=fake_embedding_dimension,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return load_settings_from_env()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
