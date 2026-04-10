"""Project-scoped AI settings endpoints."""

from __future__ import annotations

import uuid
from typing import cast

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.core.config import get_settings
from app.db.session import get_db_session
from app.models.domain import MainDocument, ProjectMembership, RetrievalConfig
from app.schemas.ai import AISettingsResponse, AISettingsUpdateRequest, RetrievalConfigPayload

router = APIRouter(tags=["ai-settings"])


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


def _resolve_main_document(db: Session, *, project_id: str) -> MainDocument:
    main_document = db.scalar(select(MainDocument).where(MainDocument.project_id == project_id))
    if main_document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Main document not found")
    return main_document


def _build_settings_response(
    *,
    retrieval_config: RetrievalConfig | None,
    main_document: MainDocument,
) -> AISettingsResponse:
    runtime_settings = get_settings()
    return AISettingsResponse(
        retrieval_config=RetrievalConfigPayload(
            top_k=retrieval_config.top_k if retrieval_config is not None else 8,
            score_threshold=float(retrieval_config.score_threshold) if retrieval_config is not None else 0.0,
            max_chunks=retrieval_config.max_chunks if retrieval_config is not None else 12,
        ),
        default_llm_provider=runtime_settings.llm_provider,
        default_model=main_document.ask_ai_model_key or runtime_settings.llm_model,
    )


@router.get("/projects/{project_id}/ai-settings", response_model=AISettingsResponse)
def get_ai_settings(
    project_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> AISettingsResponse:
    _membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)

    main_document = _resolve_main_document(db, project_id=project_id)
    retrieval_config = db.scalar(select(RetrievalConfig).where(RetrievalConfig.project_id == project_id))
    return _build_settings_response(retrieval_config=retrieval_config, main_document=main_document)


@router.put("/projects/{project_id}/ai-settings", response_model=AISettingsResponse)
def update_ai_settings(
    project_id: str,
    payload: AISettingsUpdateRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> AISettingsResponse:
    _membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    main_document = _resolve_main_document(db, project_id=project_id)

    retrieval_config = db.scalar(select(RetrievalConfig).where(RetrievalConfig.project_id == project_id))
    if retrieval_config is None:
        retrieval_config = RetrievalConfig(
            id=str(uuid.uuid4()),
            project_id=project_id,
            main_document_id=main_document.id,
            updated_by_user_id=current_user.user_id,
        )

    retrieval_config.top_k = payload.top_k
    retrieval_config.score_threshold = cast(int, payload.score_threshold)
    retrieval_config.max_chunks = payload.max_chunks
    retrieval_config.updated_by_user_id = current_user.user_id

    main_document.ask_ai_model_key = payload.model_key

    db.add(retrieval_config)
    db.add(main_document)
    db.commit()
    db.refresh(main_document)
    db.refresh(retrieval_config)

    return _build_settings_response(retrieval_config=retrieval_config, main_document=main_document)
