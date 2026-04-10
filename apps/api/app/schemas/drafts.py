"""Pydantic schemas for draft and private interaction APIs."""

from __future__ import annotations

from datetime import datetime
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field

from app.models.domain import DraftIntent, DraftStatus, InteractionMessageRole, ReviewAction


class DraftCitationItem(BaseModel):
    source_document_version_id: str
    chunk_id: str = Field(max_length=64)
    excerpt: str
    locator_metadata: dict[str, Any] | None = None


class DraftCreateRequest(BaseModel):
    target_section_id: str = Field(min_length=1, max_length=64)
    content_markdown: str = Field(min_length=1)
    thread_id: str | None = None
    citations: list[DraftCitationItem] | None = None


class DraftUpdateRequest(BaseModel):
    content_markdown: str = Field(min_length=1)


class ReviewDecisionItem(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    reviewer_user_id: str
    action: ReviewAction
    comment: str | None
    approved_snapshot_hash: str | None
    approved_target_section_version_hash: str | None
    decided_at: datetime


class InteractionMessageResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    thread_id: str
    role: InteractionMessageRole
    content: str
    created_at: datetime


class DraftResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    author_user_id: str
    author_display_name: str | None = None
    target_section_id: str
    draft_intent: DraftIntent
    status: DraftStatus
    content_markdown: str
    snapshot_hash: str
    target_section_version_hash: str | None
    private_interaction_thread_id: str | None
    created_at: datetime
    updated_at: datetime
    citation_count: int = 0
    citations: list[DraftCitationItem] = []
    review_decisions: list[ReviewDecisionItem] = []
    thread_messages: list[InteractionMessageResponse] = []


class DraftIdResponse(BaseModel):
    draft_id: str


class InteractionThreadCreate(BaseModel):
    target_section_id: str = Field(min_length=1, max_length=64)
    quoted_snippet_text: str | None = None
    quoted_snippet_locator: dict[str, Any] | None = None


class InteractionMessageCreate(BaseModel):
    role: InteractionMessageRole
    content: str = Field(min_length=1)


class InteractionThreadResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: str
    target_section_id: str
    quoted_snippet_text: str | None
    quoted_snippet_locator: dict[str, Any] | None
    created_at: datetime
    messages: list[InteractionMessageResponse] = []


class InteractionThreadIdResponse(BaseModel):
    thread_id: str


class InteractionMessageIdResponse(BaseModel):
    message_id: str
