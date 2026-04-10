"""Draft review decision and re-review endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.v1.auth import get_current_user
from app.core.auth import BackendTokenClaims
from app.db.session import get_db_session
from app.models.domain import Draft, DraftStatus, ProjectMembership, ReviewAction, ReviewDecision, User
from app.schemas.reviews import (
    DraftStatusUpdate,
    ReviewDecisionListItem,
    ReviewerInfo,
    ReviewListResponse,
    ReviewResponse,
    ReviewSubmitRequest,
)
from app.services.review import can_review, validate_draft_unchanged

router = APIRouter(tags=["reviews"])


def _require_draft(db: Session, *, draft_id: str) -> Draft:
    draft = db.get(Draft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")
    return draft


def _require_project_membership(db: Session, *, project_id: str, user_id: str) -> ProjectMembership:
    membership = db.scalar(
        select(ProjectMembership).where(
            ProjectMembership.project_id == project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return membership


@router.post("/drafts/{draft_id}/review", response_model=ReviewResponse)
def submit_review_decision(
    draft_id: str,
    payload: ReviewSubmitRequest,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> ReviewResponse:
    draft = _require_draft(db, draft_id=draft_id)

    if draft.status != DraftStatus.pending:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only pending drafts can be reviewed")

    if draft.author_user_id == current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Draft author cannot review own draft")

    if not can_review(draft, current_user.user_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only project members can review drafts")

    approved_snapshot_hash: str | None = None
    approved_target_section_version_hash: str | None = None

    if payload.action == ReviewAction.approve:
        if not validate_draft_unchanged(draft):
            draft.status = DraftStatus.stale
            db.add(draft)
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Draft hashes no longer match current section state",
            )

        approved_snapshot_hash = draft.snapshot_hash
        approved_target_section_version_hash = draft.target_section_version_hash
        draft.status = DraftStatus.approved
    else:
        draft.status = DraftStatus.rejected

    review_decision = ReviewDecision(
        id=str(uuid.uuid4()),
        draft_id=draft.id,
        reviewer_user_id=current_user.user_id,
        action=payload.action,
        comment=payload.comment,
        approved_snapshot_hash=approved_snapshot_hash,
        approved_target_section_version_hash=approved_target_section_version_hash,
    )

    db.add(review_decision)
    db.add(draft)
    db.commit()

    return ReviewResponse(review_decision_id=review_decision.id)


@router.get("/drafts/{draft_id}/reviews", response_model=ReviewListResponse)
def list_review_decisions(
    draft_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> ReviewListResponse:
    draft = _require_draft(db, draft_id=draft_id)
    _membership = _require_project_membership(db, project_id=draft.project_id, user_id=current_user.user_id)

    rows = db.execute(
        select(ReviewDecision, User)
        .join(User, User.id == ReviewDecision.reviewer_user_id)
        .where(ReviewDecision.draft_id == draft.id)
        .order_by(ReviewDecision.decided_at.desc())
    ).all()

    return ReviewListResponse(
        reviews=[
            ReviewDecisionListItem(
                id=decision.id,
                reviewer=ReviewerInfo(
                    user_id=reviewer.id,
                    display_name=reviewer.display_name,
                    avatar_url=reviewer.avatar_url,
                ),
                action=decision.action,
                comment=decision.comment,
                decided_at=decision.decided_at,
            )
            for decision, reviewer in rows
        ]
    )


@router.post("/drafts/{draft_id}/request-review", response_model=DraftStatusUpdate)
def request_rereview(
    draft_id: str,
    db: Session = Depends(get_db_session),
    current_user: BackendTokenClaims = Depends(get_current_user),
) -> DraftStatusUpdate:
    draft = _require_draft(db, draft_id=draft_id)

    if draft.author_user_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only draft author can request re-review")

    if draft.status != DraftStatus.rejected:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Only rejected drafts can request re-review")

    draft.status = DraftStatus.pending
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return DraftStatusUpdate(status=draft.status)
