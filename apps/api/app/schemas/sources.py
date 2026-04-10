"""Pydantic schemas for source upload and listing APIs."""

from __future__ import annotations

from datetime import datetime
from typing import ClassVar

from pydantic import BaseModel, ConfigDict

from app.models.domain import IngestionStatus, SourceKind


class SourceUploadRequest(BaseModel):
    filename: str
    mime_type: str


class SourceUploadResponse(BaseModel):
    source_id: str
    version_id: str
    storage_path: str


class SourceVersionResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    source_document_id: str
    version_number: int
    storage_path: str
    file_hash: str
    file_size_bytes: int
    mime_type: str
    uploader_user_id: str
    ingest_status: IngestionStatus
    created_at: datetime


class SourceListResponse(BaseModel):
    id: str
    project_id: str
    title: str
    source_kind: SourceKind
    is_archived: bool
    created_by_user_id: str
    created_at: datetime
    latest_version_id: str | None
    latest_version_number: int | None
    latest_storage_path: str | None
    ingest_status: IngestionStatus | None


class SourceDetailResponse(BaseModel):
    id: str
    project_id: str
    title: str
    source_kind: SourceKind
    is_archived: bool
    created_by_user_id: str
    created_at: datetime
    latest_version: SourceVersionResponse | None
