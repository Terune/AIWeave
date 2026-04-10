"""Pydantic schemas for project and membership APIs."""

from __future__ import annotations

from typing import ClassVar
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.domain import MembershipRole


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class ProjectUpdate(BaseModel):
    name: str = Field(min_length=1, max_length=255)


class ProjectResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    slug: str
    name: str
    created_by_user_id: str
    created_at: datetime
    updated_at: datetime


class MembershipCreate(BaseModel):
    user_id: str
    role: MembershipRole = MembershipRole.member


class MembershipUpdate(BaseModel):
    role: MembershipRole


class MembershipResponse(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(from_attributes=True)

    id: str
    project_id: str
    user_id: str
    role: MembershipRole
    created_at: datetime
