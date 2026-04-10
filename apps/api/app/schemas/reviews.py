"""Pydantic schemas for draft review workflows."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel

from app.models.domain import DraftStatus, ReviewAction


class ReviewSubmitRequest(BaseModel):
    action: ReviewAction
    comment: str | None = None


class ReviewResponse(BaseModel):
    review_decision_id: str


class ReviewerInfo(BaseModel):
    user_id: str
    display_name: str
    avatar_url: str | None = None


class ReviewDecisionListItem(BaseModel):
    id: str
    reviewer: ReviewerInfo
    action: ReviewAction
    comment: str | None = None
    decided_at: datetime


class ReviewListResponse(BaseModel):
    reviews: list[ReviewDecisionListItem]


class DraftStatusUpdate(BaseModel):
    status: DraftStatus
