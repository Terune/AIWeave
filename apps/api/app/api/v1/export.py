"""Export endpoints for project documents and drafts."""

from __future__ import annotations

import re
from collections.abc import Sequence
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import Draft, MainDocument, MainDocumentSection, MainDocumentSectionVersion, Project, ProjectMembership

router = APIRouter(tags=["export"])


class ExportFormat(str, Enum):
    markdown = "markdown"
    pdf = "pdf"


def _sanitize_filename(name: str) -> str:
    lowered = name.strip().lower()
    sanitized = re.sub(r"[^a-z0-9]+", "-", lowered).strip("-")
    return sanitized or "export"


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


def _resolve_project(db: Session, *, project_id: str) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return project


def _resolve_main_document(db: Session, *, project_id: str) -> MainDocument:
    main_document = db.scalar(select(MainDocument).where(MainDocument.project_id == project_id))
    if main_document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Main document not found")
    return main_document


def _render_project_markdown(*, project_name: str, sections: Sequence[tuple[MainDocumentSection, MainDocumentSectionVersion | None]]) -> str:
    lines: list[str] = [f"# {project_name}", ""]

    for section, current_version in sections:
        lines.append(f"## {section.title}")
        lines.append("")

        content = current_version.content_markdown.strip() if current_version is not None else ""
        lines.append(content if content else "_No content yet._")
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def _build_markdown_download(*, content: str, filename: str) -> Response:
    headers = {"Content-Disposition": f'attachment; filename="{filename}"'}
    return Response(content=content, media_type="text/markdown; charset=utf-8", headers=headers)


@router.get("/projects/{project_id}/export")
def export_project_document(
    project_id: str,
    format: ExportFormat = Query(default=ExportFormat.markdown),
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Response:
    _membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    project = _resolve_project(db, project_id=project_id)
    main_document = _resolve_main_document(db, project_id=project_id)

    if format == ExportFormat.pdf:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="PDF export is not enabled in this MVP. Install and configure pandoc/wkhtmltopdf to support PDF generation.",
        )

    latest_version_number_subquery = (
        select(func.max(MainDocumentSectionVersion.version_number))
        .where(MainDocumentSectionVersion.main_document_section_id == MainDocumentSection.id)
        .correlate(MainDocumentSection)
        .scalar_subquery()
    )

    section_rows = db.execute(
        select(MainDocumentSection, MainDocumentSectionVersion)
        .outerjoin(
            MainDocumentSectionVersion,
            and_(
                MainDocumentSectionVersion.main_document_section_id == MainDocumentSection.id,
                MainDocumentSectionVersion.version_number == latest_version_number_subquery,
            ),
        )
        .where(MainDocumentSection.main_document_id == main_document.id)
        .order_by(MainDocumentSection.display_order.asc())
    ).all()

    sections = [(section, version) for section, version in section_rows]
    markdown_content = _render_project_markdown(project_name=project.name, sections=sections)
    filename = f"{_sanitize_filename(project.name)}-main-document.md"
    return _build_markdown_download(content=markdown_content, filename=filename)


@router.get("/drafts/{draft_id}/export")
def export_draft_markdown(
    draft_id: str,
    format: ExportFormat = Query(default=ExportFormat.markdown),
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Response:
    draft = db.get(Draft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")

    _membership = _require_project_membership(db, project_id=draft.project_id, user_id=current_user.user_id)

    if format == ExportFormat.pdf:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Draft PDF export is not supported")

    project = _resolve_project(db, project_id=draft.project_id)
    filename = f"{_sanitize_filename(project.name)}-draft-{draft.id}.md"
    content = draft.content_markdown if draft.content_markdown.endswith("\n") else f"{draft.content_markdown}\n"
    return _build_markdown_download(content=content, filename=filename)
