"""Ingestion trigger and job status endpoints."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import IngestionJob, IngestionStatus, SourceDocument, SourceDocumentVersion
from app.schemas.ingestion import IngestionJobResponse, IngestionTriggerResponse
from app.services.ingestion import get_latest_source_version_id, process_document

router = APIRouter(tags=["ingestion"])


def _utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


def _resolve_latest_version(*, db: Session, source_id: str) -> SourceDocumentVersion:
    source = db.get(SourceDocument, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source document not found")

    latest_version_id = get_latest_source_version_id(source_id=source_id, db=db)
    if latest_version_id is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source document version not found")

    source_version = db.get(SourceDocumentVersion, latest_version_id)
    if source_version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source document version not found")

    return source_version


def _create_ingestion_job(
    *,
    db: Session,
    source_version: SourceDocumentVersion,
    triggered_by_user_id: str,
) -> IngestionJob:
    latest_attempt = db.scalar(
        select(func.max(IngestionJob.attempt_number)).where(
            IngestionJob.source_document_version_id == source_version.id,
        )
    )
    attempt_number = int(latest_attempt or 0) + 1

    source_document = db.get(SourceDocument, source_version.source_document_id)
    if source_document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Source document not found")

    ingestion_job = IngestionJob(
        project_id=source_document.project_id,
        source_document_version_id=source_version.id,
        triggered_by_user_id=triggered_by_user_id,
        status=IngestionStatus.uploaded,
        attempt_number=attempt_number,
    )
    db.add(ingestion_job)
    db.commit()
    db.refresh(ingestion_job)
    return ingestion_job


def _run_job(*, db: Session, job: IngestionJob) -> IngestionJob:
    try:
        process_document(job.source_document_version_id, db)
        refreshed_job = db.get(IngestionJob, job.id)
        source_version = db.get(SourceDocumentVersion, job.source_document_version_id)
        if refreshed_job is None or source_version is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingestion job not found")
        refreshed_job.status = source_version.ingest_status
        refreshed_job.completed_at = _utcnow()
        db.add(refreshed_job)
        db.commit()
        db.refresh(refreshed_job)
        return refreshed_job
    except Exception as exc:
        db.rollback()
        failed_job = db.get(IngestionJob, job.id)
        if failed_job is None:
            raise
        failed_job.status = IngestionStatus.failed
        failed_job.error_detail = str(exc)
        failed_job.completed_at = _utcnow()
        db.add(failed_job)
        db.commit()
        db.refresh(failed_job)
        return failed_job


@router.post("/sources/{source_id}/ingest", response_model=IngestionTriggerResponse)
def ingest_source(
    source_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> IngestionTriggerResponse:
    source_version = _resolve_latest_version(db=db, source_id=source_id)
    job = _create_ingestion_job(db=db, source_version=source_version, triggered_by_user_id=current_user.user_id)
    completed_job = _run_job(db=db, job=job)
    return IngestionTriggerResponse(job_id=completed_job.id, status=completed_job.status)


@router.get("/ingestion-jobs/{job_id}", response_model=IngestionJobResponse)
def get_ingestion_job(
    job_id: str,
    db: Session = Depends(get_db_session),
    _current_user: BackendTokenClaims = Depends(get_current_user),
) -> IngestionJob:
    ingestion_job = db.get(IngestionJob, job_id)
    if ingestion_job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ingestion job not found")
    return ingestion_job


@router.post("/sources/{source_id}/reingest", response_model=IngestionTriggerResponse)
def reingest_source(
    source_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> IngestionTriggerResponse:
    source_version = _resolve_latest_version(db=db, source_id=source_id)
    job = _create_ingestion_job(db=db, source_version=source_version, triggered_by_user_id=current_user.user_id)
    completed_job = _run_job(db=db, job=job)
    return IngestionTriggerResponse(job_id=completed_job.id, status=completed_job.status)
