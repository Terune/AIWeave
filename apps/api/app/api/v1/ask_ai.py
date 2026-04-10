"""Ask AI endpoints backed by fake providers and retrieval service."""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import MainDocument, ProjectMembership, RetrievalConfig
from app.schemas.ai import AskAICitation, AskAIRequest, AskAIResponse
from app.services.llm import FakeLLMProvider
from app.services.retrieval import RetrievedChunk, retrieve_relevant_chunks

router = APIRouter(tags=["ask-ai"])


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


def _build_prompt(question: str, *, section_id: str | None) -> str:
    if section_id:
        return f"Section: {section_id}\nQuestion: {question}"
    return f"Question: {question}"


def _run_generate(prompt: str, context: list[dict[str, str]]) -> str:
    provider = FakeLLMProvider()
    return asyncio.run(provider.generate(prompt, context))


def _resolve_chunk_limit(*, db: Session, project_id: str, request_count: int | None) -> int:
    retrieval_config = db.scalar(select(RetrievalConfig).where(RetrievalConfig.project_id == project_id))
    max_chunks = retrieval_config.max_chunks if retrieval_config is not None else 12
    if request_count is None:
        return max_chunks
    return min(request_count, max_chunks)


def _build_ask_ai_response(*, answer: str, chunks: list[RetrievedChunk]) -> AskAIResponse:
    citations = [
        AskAICitation(
            source_id=str(chunk["source_id"]),
            chunk_id=str(chunk["chunk_id"]),
            excerpt=str(chunk["excerpt"]),
            source_title=str(chunk["source_title"]),
        )
        for chunk in chunks
    ]
    return AskAIResponse(answer=answer, citations=citations)


@router.post("/projects/{project_id}/ask-ai", response_model=AskAIResponse)
def ask_ai(
    project_id: str,
    payload: AskAIRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> AskAIResponse:
    _membership = _require_project_membership(db, project_id=project_id, user_id=current_user.user_id)
    _main_document = _resolve_main_document(db, project_id=project_id)

    retrieved_chunks = retrieve_relevant_chunks(project_id=project_id, query=payload.question, db=db)
    chunk_limit = _resolve_chunk_limit(db=db, project_id=project_id, request_count=payload.context_chunks_count)
    context_chunks = retrieved_chunks[:chunk_limit]

    llm_context = [
        {
            "chunk_id": str(chunk["chunk_id"]),
            "source_title": str(chunk["source_title"]),
            "content": str(chunk["content"]),
        }
        for chunk in context_chunks
    ]
    answer = _run_generate(_build_prompt(payload.question, section_id=payload.section_id), llm_context)
    return _build_ask_ai_response(answer=answer, chunks=context_chunks)


@router.post("/projects/{project_id}/ask-ai/stream")
def ask_ai_stream(
    project_id: str,
    payload: AskAIRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> StreamingResponse:
    response_payload = ask_ai(project_id=project_id, payload=payload, db=db, current_user=current_user)

    def _event_stream():
        yield f"data: {response_payload.answer}\n\n"
        yield f"event: citations\ndata: {json.dumps([citation.model_dump() for citation in response_payload.citations])}\n\n"

    return StreamingResponse(_event_stream(), media_type="text/event-stream")
