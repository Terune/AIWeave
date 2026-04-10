"""Private interaction thread APIs."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import (
    InteractionMessageRole,
    MainDocument,
    MainDocumentSection,
    PrivateInteractionMessage,
    PrivateInteractionThread,
    ProjectMembership,
)
from app.schemas.drafts import (
    InteractionMessageCreate,
    InteractionMessageIdResponse,
    InteractionMessageResponse,
    InteractionThreadCreate,
    InteractionThreadIdResponse,
    InteractionThreadResponse,
)

router = APIRouter(tags=["interactions"])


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


def _resolve_thread_for_user(db: Session, *, thread_id: str, user_id: str) -> PrivateInteractionThread:
    thread = db.get(PrivateInteractionThread, thread_id)
    if thread is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interaction thread not found")

    _require_project_membership(db, project_id=thread.project_id, user_id=user_id)
    if thread.user_id != user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Interaction thread not found")

    return thread


def _list_thread_messages(db: Session, *, thread_id: str) -> list[PrivateInteractionMessage]:
    messages = db.scalars(
        select(PrivateInteractionMessage)
        .where(PrivateInteractionMessage.thread_id == thread_id)
        .order_by(PrivateInteractionMessage.created_at.asc())
    ).all()
    return list(messages)


@router.post(
    "/projects/{project_id}/interactions",
    response_model=InteractionThreadIdResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_interaction_thread(
    project_id: str,
    payload: InteractionThreadCreate,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> InteractionThreadIdResponse:
    _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    _require_target_section(db, project_id=project_id, target_section_id=payload.target_section_id)

    thread = PrivateInteractionThread(
        id=str(uuid.uuid4()),
        project_id=project_id,
        user_id=current_user.user_id,
        target_section_id=payload.target_section_id,
        quoted_snippet_text=payload.quoted_snippet_text,
        quoted_snippet_locator=payload.quoted_snippet_locator,
    )
    db.add(thread)
    db.flush()

    initial_message = PrivateInteractionMessage(
        id=str(uuid.uuid4()),
        thread_id=thread.id,
        role=InteractionMessageRole.user,
        content=payload.quoted_snippet_text or "Started private interaction thread.",
    )
    db.add(initial_message)
    db.commit()

    return InteractionThreadIdResponse(thread_id=thread.id)


@router.post("/interactions/{thread_id}/messages", response_model=InteractionMessageIdResponse, status_code=status.HTTP_201_CREATED)
def add_interaction_message(
    thread_id: str,
    payload: InteractionMessageCreate,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> InteractionMessageIdResponse:
    _thread = _resolve_thread_for_user(db, thread_id=thread_id, user_id=current_user.user_id)

    message = PrivateInteractionMessage(
        id=str(uuid.uuid4()),
        thread_id=thread_id,
        role=payload.role,
        content=payload.content,
    )
    db.add(message)
    db.commit()

    return InteractionMessageIdResponse(message_id=message.id)


@router.get("/interactions/{thread_id}", response_model=InteractionThreadResponse)
def get_interaction_thread(
    thread_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> InteractionThreadResponse:
    thread = _resolve_thread_for_user(db, thread_id=thread_id, user_id=current_user.user_id)
    messages = _list_thread_messages(db, thread_id=thread.id)

    return InteractionThreadResponse(
        id=thread.id,
        project_id=thread.project_id,
        user_id=thread.user_id,
        target_section_id=thread.target_section_id,
        quoted_snippet_text=thread.quoted_snippet_text,
        quoted_snippet_locator=thread.quoted_snippet_locator,
        created_at=thread.created_at,
        messages=[InteractionMessageResponse.model_validate(message) for message in messages],
    )


@router.get("/projects/{project_id}/interactions", response_model=list[InteractionThreadResponse])
def list_project_interaction_threads(
    project_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> list[InteractionThreadResponse]:
    _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)

    threads = db.scalars(
        select(PrivateInteractionThread)
        .where(
            PrivateInteractionThread.project_id == project_id,
            PrivateInteractionThread.user_id == current_user.user_id,
        )
        .order_by(PrivateInteractionThread.created_at.desc())
    ).all()

    return [
        InteractionThreadResponse(
            id=thread.id,
            project_id=thread.project_id,
            user_id=thread.user_id,
            target_section_id=thread.target_section_id,
            quoted_snippet_text=thread.quoted_snippet_text,
            quoted_snippet_locator=thread.quoted_snippet_locator,
            created_at=thread.created_at,
            messages=[],
        )
        for thread in threads
    ]
