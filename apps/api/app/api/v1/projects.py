"""Project CRUD endpoints."""

from __future__ import annotations

import re
import uuid

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import MembershipRole, Project, ProjectMembership
from app.schemas.projects import ProjectCreate, ProjectResponse, ProjectUpdate
from app.services.domain_bootstrap import create_project_with_main_document

router = APIRouter(prefix="/projects", tags=["projects"])


def _slugify(name: str) -> str:
    lowered = name.strip().lower()
    slug_base = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    if not slug_base:
        slug_base = "project"
    return f"{slug_base}-{str(uuid.uuid4())[:8]}"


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


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> list[Project]:
    projects = db.scalars(
        select(Project)
        .join(ProjectMembership, ProjectMembership.project_id == Project.id)
        .where(ProjectMembership.user_id == current_user.user_id)
        .order_by(Project.created_at.desc())
    ).all()
    return list(projects)


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Project:
    project, _main_document = create_project_with_main_document(
        db,
        project_slug=_slugify(payload.name),
        project_name=payload.name,
        owner_user_id=current_user.user_id,
    )
    db.commit()
    db.refresh(project)
    return project


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Project:
    _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Project:
    membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    _require_owner(membership)

    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    project.name = payload.name
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_project(
    project_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Response:
    membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    _require_owner(membership)

    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")

    db.delete(project)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
