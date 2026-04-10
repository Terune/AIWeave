"""Draft management APIs."""

from __future__ import annotations

import hashlib
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import (
    Draft,
    DraftCitation,
    DraftStatus,
    MainDocument,
    MainDocumentSection,
    MainDocumentSectionVersion,
    PrivateInteractionMessage,
    PrivateInteractionThread,
    ProjectMembership,
    ReviewDecision,
    User,
)
from app.schemas.drafts import (
    DraftCitationItem,
    DraftCreateRequest,
    DraftIdResponse,
    DraftResponse,
    DraftUpdateRequest,
    InteractionMessageResponse,
    ReviewDecisionItem,
)

router = APIRouter(tags=["drafts"])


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


def _require_target_section(db: Session, *, project_id: str, target_section_id: str) -> MainDocumentSection:
    section = db.scalar(
        select(MainDocumentSection)
        .join(MainDocument, MainDocument.id == MainDocumentSection.main_document_id)
        .where(
            MainDocument.project_id == project_id,
            MainDocumentSection.section_id == target_section_id,
        )
    )
    if section is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target section not found")
    return section


def _current_section_version_hash(db: Session, *, main_document_section_id: str) -> str | None:
    current_version = db.scalar(
        select(MainDocumentSectionVersion)
        .where(MainDocumentSectionVersion.main_document_section_id == main_document_section_id)
        .order_by(MainDocumentSectionVersion.version_number.desc())
        .limit(1)
    )
    if current_version is None:
        return None
    return current_version.version_hash


def _resolve_draft_for_user(db: Session, *, draft_id: str, user_id: str) -> Draft:
    draft = db.get(Draft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    _require_project_membership(db, project_id=draft.project_id, user_id=user_id)
    return draft


def _resolve_thread_for_author(
    db: Session,
    *,
    thread_id: str,
    project_id: str,
    user_id: str,
) -> PrivateInteractionThread:
    thread = db.scalar(
        select(PrivateInteractionThread).where(
            PrivateInteractionThread.id == thread_id,
            PrivateInteractionThread.project_id == project_id,
            PrivateInteractionThread.user_id == user_id,
        )
    )
    if thread is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interaction thread not found")
    return thread


def _build_draft_response(
    db: Session,
    *,
    draft: Draft,
    include_details: bool,
) -> DraftResponse:
    author = db.get(User, draft.author_user_id)

    citations: list[DraftCitation] = []
    review_decisions: list[ReviewDecision] = []
    thread_messages: list[PrivateInteractionMessage] = []

    if include_details:
        citations = list(
            db.scalars(
                select(DraftCitation)
                .where(DraftCitation.draft_id == draft.id)
                .order_by(DraftCitation.created_at.asc())
            ).all()
        )
        review_decisions = list(
            db.scalars(
                select(ReviewDecision)
                .where(ReviewDecision.draft_id == draft.id)
                .order_by(ReviewDecision.decided_at.asc())
            ).all()
        )
        if draft.private_interaction_thread_id is not None:
            thread_messages = list(
                db.scalars(
                    select(PrivateInteractionMessage)
                    .where(PrivateInteractionMessage.thread_id == draft.private_interaction_thread_id)
                    .order_by(PrivateInteractionMessage.created_at.asc())
                ).all()
            )

    citation_count = db.scalar(select(func.count(DraftCitation.id)).where(DraftCitation.draft_id == draft.id)) or 0

    return DraftResponse(
        id=draft.id,
        project_id=draft.project_id,
        author_user_id=draft.author_user_id,
        author_display_name=author.display_name if author is not None else None,
        target_section_id=draft.target_section_id,
        draft_intent=draft.draft_intent,
        status=draft.status,
        content_markdown=draft.content_markdown,
        snapshot_hash=draft.snapshot_hash,
        target_section_version_hash=draft.target_section_version_hash,
        private_interaction_thread_id=draft.private_interaction_thread_id,
        created_at=draft.created_at,
        updated_at=draft.updated_at,
        citation_count=int(citation_count),
        citations=[
            DraftCitationItem(
                source_document_version_id=citation.source_document_version_id,
                chunk_id=citation.chunk_id,
                excerpt=citation.excerpt,
                locator_metadata=citation.locator_metadata,
            )
            for citation in citations
        ],
        review_decisions=[ReviewDecisionItem.model_validate(decision) for decision in review_decisions],
        thread_messages=[InteractionMessageResponse.model_validate(message) for message in thread_messages],
    )


@router.post("/projects/{project_id}/drafts", response_model=DraftIdResponse, status_code=status.HTTP_201_CREATED)
def create_draft(
    project_id: str,
    payload: DraftCreateRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> DraftIdResponse:
    _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    section = _require_target_section(db, project_id=project_id, target_section_id=payload.target_section_id)

    linked_thread_id: str | None = None
    if payload.thread_id is not None:
        thread = _resolve_thread_for_author(
            db,
            thread_id=payload.thread_id,
            project_id=project_id,
            user_id=current_user.user_id,
        )
        linked_thread_id = thread.id

    snapshot_hash = hashlib.sha256(payload.content_markdown.encode()).hexdigest()[:64]
    target_section_version_hash = _current_section_version_hash(db, main_document_section_id=section.id)

    draft = Draft(
        id=str(uuid.uuid4()),
        project_id=project_id,
        author_user_id=current_user.user_id,
        target_section_id=payload.target_section_id,
        status=DraftStatus.pending,
        content_markdown=payload.content_markdown,
        snapshot_hash=snapshot_hash,
        target_section_version_hash=target_section_version_hash,
        private_interaction_thread_id=linked_thread_id,
    )
    db.add(draft)
    db.flush()

    for citation in payload.citations or []:
        db.add(
            DraftCitation(
                id=str(uuid.uuid4()),
                draft_id=draft.id,
                source_document_version_id=citation.source_document_version_id,
                chunk_id=citation.chunk_id,
                excerpt=citation.excerpt,
                locator_metadata=citation.locator_metadata,
            )
        )

    db.commit()
    return DraftIdResponse(draft_id=draft.id)


@router.get("/projects/{project_id}/drafts", response_model=list[DraftResponse])
def list_drafts(
    project_id: str,
    status_filter: DraftStatus | None = Query(default=None, alias="status"),
    target_section_id: str | None = Query(default=None),
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> list[DraftResponse]:
    _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)

    statement = select(Draft).where(Draft.project_id == project_id)
    if status_filter is not None:
        statement = statement.where(Draft.status == status_filter)
    if target_section_id is not None:
        statement = statement.where(Draft.target_section_id == target_section_id)

    drafts = db.scalars(statement.order_by(Draft.created_at.desc())).all()
    return [_build_draft_response(db, draft=draft, include_details=False) for draft in drafts]


@router.get("/drafts/{draft_id}", response_model=DraftResponse)
def get_draft(
    draft_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> DraftResponse:
    draft = _resolve_draft_for_user(db, draft_id=draft_id, user_id=current_user.user_id)
    return _build_draft_response(db, draft=draft, include_details=True)


@router.patch("/drafts/{draft_id}", response_model=DraftResponse)
def update_draft(
    draft_id: str,
    payload: DraftUpdateRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> DraftResponse:
    draft = _resolve_draft_for_user(db, draft_id=draft_id, user_id=current_user.user_id)

    if draft.author_user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only draft author can modify this draft")
    if draft.status != DraftStatus.pending:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only pending drafts can be modified")

    draft.content_markdown = payload.content_markdown
    draft.snapshot_hash = hashlib.sha256(payload.content_markdown.encode()).hexdigest()[:64]
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return _build_draft_response(db, draft=draft, include_details=True)


@router.delete("/drafts/{draft_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_draft(
    draft_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> Response:
    draft = _resolve_draft_for_user(db, draft_id=draft_id, user_id=current_user.user_id)

    if draft.author_user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only draft author can delete this draft")
    if draft.status != DraftStatus.pending:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only pending drafts can be deleted")

    db.delete(draft)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
