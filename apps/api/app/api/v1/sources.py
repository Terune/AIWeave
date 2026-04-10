"""Source document upload and storage endpoints."""

from __future__ import annotations

import hashlib
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import IngestionStatus, ProjectMembership, SourceDocument, SourceDocumentVersion, SourceKind
from app.schemas.sources import SourceDetailResponse, SourceListResponse, SourceUploadResponse, SourceVersionResponse
from app.services.storage import generate_storage_path, save_file

router = APIRouter(tags=["sources"])

ALLOWED_MIME_TYPES: dict[str, SourceKind] = {
    "application/pdf": SourceKind.pdf,
    "text/markdown": SourceKind.md,
    "text/x-markdown": SourceKind.md,
    "text/plain": SourceKind.txt,
}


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


def _latest_version_subquery():
    return (
        select(
            SourceDocumentVersion.source_document_id.label("source_document_id"),
            SourceDocumentVersion.version_number.label("max_version_number"),
        )
        .group_by(SourceDocumentVersion.source_document_id)
        .subquery()
    )


def _resolve_source_for_user(db: Session, *, source_id: str, user_id: str) -> SourceDocument:
    source = db.get(SourceDocument, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source not found")

    _membership = _require_project_membership(db, project_id=source.project_id, user_id=user_id)
    return source


def _build_source_list_row(source: SourceDocument, latest_version: SourceDocumentVersion | None) -> SourceListResponse:
    return SourceListResponse(
        id=source.id,
        project_id=source.project_id,
        title=source.title,
        source_kind=source.source_kind,
        is_archived=source.is_archived,
        created_by_user_id=source.created_by_user_id,
        created_at=source.created_at,
        latest_version_id=latest_version.id if latest_version is not None else None,
        latest_version_number=latest_version.version_number if latest_version is not None else None,
        latest_storage_path=latest_version.storage_path if latest_version is not None else None,
        ingest_status=latest_version.ingest_status if latest_version is not None else None,
    )


@router.post("/projects/{project_id}/sources", response_model=SourceUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_source(
    project_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> SourceUploadResponse:
    _membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)

    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported file type")

    if not file.filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing filename")

    file_bytes = await file.read()
    file_hash = hashlib.sha256(file_bytes).hexdigest()

    source_document = SourceDocument(
        id=str(uuid.uuid4()),
        project_id=project_id,
        title=file.filename,
        source_kind=ALLOWED_MIME_TYPES[file.content_type],
        created_by_user_id=current_user.user_id,
    )
    db.add(source_document)
    db.flush()

    version = SourceDocumentVersion(
        id=str(uuid.uuid4()),
        source_document_id=source_document.id,
        version_number=1,
        storage_path="",
        file_hash=file_hash,
        file_size_bytes=len(file_bytes),
        mime_type=file.content_type,
        uploader_user_id=current_user.user_id,
        ingest_status=IngestionStatus.uploaded,
    )

    storage_path = generate_storage_path(
        project_id,
        file.filename,
        source_id=source_document.id,
        version_id=version.id,
    )
    persisted_path = save_file(file_bytes, storage_path)
    version.storage_path = persisted_path

    db.add(version)
    db.commit()

    return SourceUploadResponse(source_id=source_document.id, version_id=version.id, storage_path=persisted_path)


@router.get("/projects/{project_id}/sources", response_model=list[SourceListResponse])
def list_sources(
    project_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> list[SourceListResponse]:
    _membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)

    latest_version_sq = _latest_version_subquery()
    rows = db.execute(
        select(SourceDocument, SourceDocumentVersion)
        .outerjoin(
            latest_version_sq,
            latest_version_sq.c.source_document_id == SourceDocument.id,
        )
        .outerjoin(
            SourceDocumentVersion,
            (SourceDocumentVersion.source_document_id == SourceDocument.id)
            & (SourceDocumentVersion.version_number == latest_version_sq.c.max_version_number),
        )
        .where(
            SourceDocument.project_id == project_id,
            SourceDocument.is_archived.is_(False),
        )
        .order_by(desc(SourceDocument.created_at))
    ).all()
    return [_build_source_list_row(source, latest_version) for source, latest_version in rows]


@router.get("/sources/{source_id}", response_model=SourceDetailResponse)
def get_source_details(
    source_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> SourceDetailResponse:
    source = _resolve_source_for_user(db, source_id=source_id, user_id=current_user.user_id)

    latest_version = db.scalar(
        select(SourceDocumentVersion)
        .where(SourceDocumentVersion.source_document_id == source.id)
        .order_by(SourceDocumentVersion.version_number.desc())
        .limit(1)
    )

    return SourceDetailResponse(
        id=source.id,
        project_id=source.project_id,
        title=source.title,
        source_kind=source.source_kind,
        is_archived=source.is_archived,
        created_by_user_id=source.created_by_user_id,
        created_at=source.created_at,
        latest_version=SourceVersionResponse.model_validate(latest_version) if latest_version is not None else None,
    )


@router.get("/sources/{source_id}/versions", response_model=list[SourceVersionResponse])
def list_source_versions(
    source_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> list[SourceDocumentVersion]:
    source = _resolve_source_for_user(db, source_id=source_id, user_id=current_user.user_id)
    versions = db.scalars(
        select(SourceDocumentVersion)
        .where(SourceDocumentVersion.source_document_id == source.id)
        .order_by(SourceDocumentVersion.version_number.desc())
    ).all()
    return list(versions)


@router.delete("/sources/{source_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def archive_source(
    source_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Response:
    source = _resolve_source_for_user(db, source_id=source_id, user_id=current_user.user_id)
    if source.is_archived:
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    source.is_archived = True
    db.add(source)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
