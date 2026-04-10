"""Project membership management endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import MembershipRole, ProjectMembership, User
from app.schemas.projects import MembershipCreate, MembershipResponse, MembershipUpdate

router = APIRouter(prefix="/projects/{project_id}/members", tags=["memberships"])


def _require_project_membership(
    db: Session,
    *,
    project_id: str,
    user_id: str,
) -> ProjectMembership:
    membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return membership


def _require_owner(membership: ProjectMembership) -> None:
    if membership.role != MembershipRole.owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner role required")


@router.get("", response_model=list[MembershipResponse])
def list_members(
    project_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> list[ProjectMembership]:
    _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    memberships = db.scalars(
        select(ProjectMembership)
        .where(ProjectMembership.project_id == project_id)
        .order_by(ProjectMembership.created_at.asc())
    ).all()
    return list(memberships)


@router.post("", response_model=MembershipResponse, status_code=status.HTTP_201_CREATED)
def add_member(
    project_id: str,
    payload: MembershipCreate,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> ProjectMembership:
    current_membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    _require_owner(current_membership)

    target_user = db.get(User, payload.user_id)
    if target_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    existing_membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == payload.user_id,
        )
    )
    if existing_membership is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="User is already a project member")

    membership = ProjectMembership(
        id=str(uuid.uuid4()),
        project_id=project_id,
        user_id=payload.user_id,
        role=payload.role,
    )
    db.add(membership)
    db.commit()
    db.refresh(membership)
    return membership


@router.patch("/{user_id}", response_model=MembershipResponse)
def update_member_role(
    project_id: str,
    user_id: str,
    payload: MembershipUpdate,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> ProjectMembership:
    current_membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    _require_owner(current_membership)

    target_membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if target_membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")

    if target_membership.role == MembershipRole.owner and payload.role != MembershipRole.owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot modify owner role")

    target_membership.role = payload.role
    db.add(target_membership)
    db.commit()
    db.refresh(target_membership)
    return target_membership


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def remove_member(
    project_id: str,
    user_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Response:
    current_membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    _require_owner(current_membership)

    target_membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if target_membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Membership not found")

    if target_membership.role == MembershipRole.owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot remove owner membership")

    db.delete(target_membership)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
