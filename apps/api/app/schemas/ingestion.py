"""Schemas for ingestion API endpoints."""

from __future__ import annotations

from datetime import datetime
from typing import ClassVar

from pydantic import BaseModel, ConfigDict

from app.models.domain import IngestionStatus


class IngestionTriggerResponse(BaseModel):
    job_id: str
    status: IngestionStatus


class IngestionJobResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    source_document_version_id: str
    triggered_by_user_id: str
    status: IngestionStatus
    attempt_number: int
    error_detail: str | None
    started_at: datetime
    completed_at: datetime | None
