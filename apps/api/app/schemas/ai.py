"""Pydantic schemas for AI settings and Ask AI APIs."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class RetrievalConfigPayload(BaseModel):
    top_k: int = Field(ge=1)
    score_threshold: float = Field(ge=0.0)
    max_chunks: int = Field(ge=1)


class AISettingsResponse(BaseModel):
    retrieval_config: RetrievalConfigPayload
    default_llm_provider: str
    default_model: str | None


class AISettingsUpdateRequest(BaseModel):
    model_config = ConfigDict(protected_namespaces=())

    top_k: int = Field(ge=1)
    score_threshold: float = Field(ge=0.0)
    max_chunks: int = Field(ge=1)
    model_key: str | None = Field(default=None, max_length=120)


class AskAIRequest(BaseModel):
    question: str = Field(min_length=1)
    section_id: str | None = Field(default=None, max_length=64)
    context_chunks_count: int | None = Field(default=None, ge=1)


class AskAICitation(BaseModel):
    source_id: str
    chunk_id: str
    excerpt: str
    source_title: str


class AskAIResponse(BaseModel):
    answer: str
    citations: list[AskAICitation]
