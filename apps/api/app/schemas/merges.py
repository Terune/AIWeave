"""Pydantic schemas for merge and revision history APIs."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class MergeRequest(BaseModel):
    merge_mode: str


class MergeResponse(BaseModel):
    merge_event_id: str
    new_section_version_id: str


class RevisionHistoryItem(BaseModel):
    section_id: str
    section_version_id: str
    version_number: int
    version_hash: str
    merge_event_id: str | None
    merge_mode: str | None
    merged_by_user_id: str | None
    merged_at: datetime | None
    is_revert: bool


class DiffResponse(BaseModel):
    diff_markdown: str


class RevertRequest(BaseModel):
    target_version_id: str
