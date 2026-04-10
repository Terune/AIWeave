"""Merge execution and revision history endpoints."""

from __future__ import annotations

import difflib
import hashlib
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import (
    Draft,
    DraftIntent,
    DraftStatus,
    MainDocument,
    MainDocumentSection,
    MainDocumentSectionVersion,
    MembershipRole,
    MergeChangeSummary,
    MergeEvent,
    MergeMode,
    ProjectMembership,
    ReviewAction,
    ReviewDecision,
)
from app.schemas.merges import DiffResponse, MergeRequest, MergeResponse, RevertRequest, RevisionHistoryItem
from app.services.merge import MergeServiceError, generate_version_hash, merge_draft

router = APIRouter(tags=["merges"])


def _require_project_owner(db: Session, *, project_id: str, user_id: str) -> ProjectMembership:
    membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    if membership.role != MembershipRole.owner:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Owner role required")
    return membership


def _require_main_document_owner(db: Session, *, main_document_id: str, user_id: str) -> MainDocument:
    main_document = db.get(MainDocument, main_document_id)
    if main_document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Main document not found")
    _require_project_owner(db, project_id=main_document.project_id, user_id=user_id)
    return main_document


def _line_diff_markdown(*, from_content: str, to_content: str) -> str:
    lines = difflib.unified_diff(
        from_content.splitlines(),
        to_content.splitlines(),
        fromfile="from",
        tofile="to",
        lineterm="",
    )
    return "\n".join(lines)


@router.post("/drafts/{draft_id}/merge", response_model=MergeResponse)
def execute_merge(
    draft_id: str,
    payload: MergeRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> MergeResponse:
    draft = db.get(Draft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")

    _require_project_owner(db, project_id=draft.project_id, user_id=current_user.user_id)

    try:
        merge_event = merge_draft(draft_id=draft_id, merge_mode=payload.merge_mode, db=db, user_id=current_user.user_id)
    except MergeServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    db.commit()
    db.refresh(merge_event)

    return MergeResponse(
        merge_event_id=merge_event.id,
        new_section_version_id=merge_event.resulting_section_version_id,
    )


@router.get("/main-documents/{main_document_id}/history", response_model=list[RevisionHistoryItem])
def get_revision_history(
    main_document_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> list[RevisionHistoryItem]:
    _main_document = _require_main_document_owner(db, main_document_id=main_document_id, user_id=current_user.user_id)

    rows = db.execute(
        select(MainDocumentSection, MainDocumentSectionVersion, MergeEvent, Draft)
        .join(
            MainDocumentSectionVersion,
            MainDocumentSectionVersion.main_document_section_id == MainDocumentSection.id,
        )
        .outerjoin(
            MergeEvent,
            MergeEvent.resulting_section_version_id == MainDocumentSectionVersion.id,
        )
        .outerjoin(Draft, Draft.id == MergeEvent.draft_id)
        .where(MainDocumentSection.main_document_id == main_document_id)
        .order_by(MainDocumentSection.section_id.asc(), MainDocumentSectionVersion.version_number.desc())
    ).all()

    return [
        RevisionHistoryItem(
            section_id=section.section_id,
            section_version_id=section_version.id,
            version_number=section_version.version_number,
            version_hash=section_version.version_hash,
            merge_event_id=merge_event.id if merge_event is not None else None,
            merge_mode=merge_event.merge_mode.value if merge_event is not None else None,
            merged_by_user_id=merge_event.merged_by_user_id if merge_event is not None else None,
            merged_at=merge_event.merged_at if merge_event is not None else None,
            is_revert=(draft.draft_intent == DraftIntent.revert_restore) if draft is not None else False,
        )
        for section, section_version, merge_event, draft in rows
    ]


@router.get("/main-documents/{main_document_id}/diff", response_model=DiffResponse)
def compare_versions(
    main_document_id: str,
    from_version_id: str = Query(...),
    to_version_id: str = Query(...),
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> DiffResponse:
    _main_document = _require_main_document_owner(db, main_document_id=main_document_id, user_id=current_user.user_id)

    from_row = db.execute(
        select(MainDocumentSectionVersion, MainDocumentSection)
        .join(MainDocumentSection, MainDocumentSection.id == MainDocumentSectionVersion.main_document_section_id)
        .where(MainDocumentSectionVersion.id == from_version_id)
    ).one_or_none()
    to_row = db.execute(
        select(MainDocumentSectionVersion, MainDocumentSection)
        .join(MainDocumentSection, MainDocumentSection.id == MainDocumentSectionVersion.main_document_section_id)
        .where(MainDocumentSectionVersion.id == to_version_id)
    ).one_or_none()

    if from_row is None or to_row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section version not found")

    from_version, from_section = from_row
    to_version, to_section = to_row
    if from_section.main_document_id != main_document_id or to_section.main_document_id != main_document_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Versions must belong to the requested main document")

    return DiffResponse(
        diff_markdown=_line_diff_markdown(
            from_content=from_version.content_markdown,
            to_content=to_version.content_markdown,
        )
    )


@router.post("/sections/{section_id}/revert", response_model=MergeResponse)
def revert_section(
    section_id: str,
    payload: RevertRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> MergeResponse:
    section = db.get(MainDocumentSection, section_id)
    if section is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Section not found")

    main_document = db.get(MainDocument, section.main_document_id)
    if main_document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Main document not found")

    _require_project_owner(db, project_id=main_document.project_id, user_id=current_user.user_id)

    target_version = db.get(MainDocumentSectionVersion, payload.target_version_id)
    if target_version is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Target version not found")
    if target_version.main_document_section_id != section.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Target version does not belong to section")

    current_version = db.scalar(
        select(MainDocumentSectionVersion)
        .where(MainDocumentSectionVersion.main_document_section_id == section.id)
        .order_by(MainDocumentSectionVersion.version_number.desc())
    )
    if current_version is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Section has no versions to revert")

    new_content = target_version.content_markdown
    new_version_number = current_version.version_number + 1
    new_hash = generate_version_hash(
        db=db,
        content_markdown=new_content,
        main_document_section_id=section.id,
        version_number=new_version_number,
    )
    new_version = MainDocumentSectionVersion(
        id=str(uuid.uuid4()),
        main_document_section_id=section.id,
        version_number=new_version_number,
        version_hash=new_hash,
        content_markdown=new_content,
        created_by_user_id=current_user.user_id,
    )
    db.add(new_version)
    db.flush()

    draft_snapshot_hash = hashlib.sha256(f"revert:{target_version.id}:{new_content}".encode("utf-8")).hexdigest()
    draft = Draft(
        id=str(uuid.uuid4()),
        project_id=main_document.project_id,
        author_user_id=current_user.user_id,
        target_section_id=section.section_id,
        draft_intent=DraftIntent.revert_restore,
        status=DraftStatus.approved,
        content_markdown=new_content,
        snapshot_hash=draft_snapshot_hash,
        target_section_version_hash=current_version.version_hash,
        restore_section_version_id=target_version.id,
    )
    db.add(draft)
    db.flush()

    review_decision = ReviewDecision(
        id=str(uuid.uuid4()),
        draft_id=draft.id,
        reviewer_user_id=current_user.user_id,
        action=ReviewAction.approve,
        comment=f"Revert approved to version {target_version.version_number}",
        approved_snapshot_hash=draft.snapshot_hash,
        approved_target_section_version_hash=draft.target_section_version_hash,
    )
    db.add(review_decision)
    db.flush()

    merge_event = MergeEvent(
        id=str(uuid.uuid4()),
        project_id=main_document.project_id,
        draft_id=draft.id,
        review_decision_id=review_decision.id,
        resulting_section_version_id=new_version.id,
        merge_mode=MergeMode.replace,
        merged_snapshot_hash=review_decision.approved_snapshot_hash,
        target_section_version_hash=review_decision.approved_target_section_version_hash,
        target_section_id=section.section_id,
        draft_author_user_id=draft.author_user_id,
        reviewer_user_id=review_decision.reviewer_user_id,
        merged_by_user_id=current_user.user_id,
    )
    db.add(merge_event)
    db.flush()

    db.add(
        MergeChangeSummary(
            id=str(uuid.uuid4()),
            merge_event_id=merge_event.id,
            summary_markdown=f"Reverted section to version {target_version.version_number}.",
        )
    )

    draft.status = DraftStatus.merged
    db.add(draft)

    db.commit()

    return MergeResponse(
        merge_event_id=merge_event.id,
        new_section_version_id=new_version.id,
    )
