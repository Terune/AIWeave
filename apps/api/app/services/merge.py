"""Merge and revision history domain service helpers."""

from __future__ import annotations

import difflib
import hashlib
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.domain import (
    Draft,
    DraftCitation,
    DraftStatus,
    MainDocument,
    MainDocumentSection,
    MainDocumentSectionVersion,
    MergeChangeSummary,
    MergeEvent,
    MergeEventCitation,
    MergeMode,
    ReviewAction,
    ReviewDecision,
)


class MergeServiceError(ValueError):
    """Raised when merge invariants are violated."""


def apply_merge(draft_content: str, current_content: str, mode: str) -> str:
    """Apply a merge strategy to produce the next section content."""
    if mode == MergeMode.append.value:
        return f"{current_content}\n\n{draft_content}"
    if mode == MergeMode.replace.value:
        return draft_content
    raise MergeServiceError("Unsupported merge mode")


def _build_simple_diff_summary(*, before: str, after: str) -> str:
    diff_lines = list(
        difflib.unified_diff(
            before.splitlines(),
            after.splitlines(),
            fromfile="before",
            tofile="after",
            lineterm="",
        )
    )
    added_count = sum(1 for line in diff_lines if line.startswith("+") and not line.startswith("+++"))
    removed_count = sum(1 for line in diff_lines if line.startswith("-") and not line.startswith("---"))
    return f"Added {added_count} line(s), removed {removed_count} line(s)."


def _resolve_or_create_section(
    *,
    db: Session,
    main_document_id: str,
    target_section_id: str,
) -> MainDocumentSection:
    section = db.scalar(
        select(MainDocumentSection).where(
            MainDocumentSection.main_document_id == main_document_id,
            MainDocumentSection.section_id == target_section_id,
        )
    )
    if section is not None:
        return section

    max_display_order = db.scalar(
        select(func.max(MainDocumentSection.display_order)).where(MainDocumentSection.main_document_id == main_document_id)
    )
    section = MainDocumentSection(
        id=str(uuid.uuid4()),
        main_document_id=main_document_id,
        section_id=target_section_id,
        title=target_section_id.replace("-", " ").title(),
        display_order=(max_display_order or 0) + 1,
    )
    db.add(section)
    db.flush()
    return section


def generate_version_hash(
    *,
    db: Session,
    content_markdown: str,
    main_document_section_id: str,
    version_number: int,
) -> str:
    """Generate a deterministic version hash and avoid global hash collisions."""
    content_hash = hashlib.sha256(content_markdown.encode("utf-8")).hexdigest()
    existing = db.scalar(
        select(MainDocumentSectionVersion.id).where(MainDocumentSectionVersion.version_hash == content_hash)
    )
    if existing is None:
        return content_hash

    attempt = 1
    while True:
        candidate = hashlib.sha256(
            f"{content_markdown}\n{main_document_section_id}:{version_number}:{attempt}".encode("utf-8")
        ).hexdigest()
        collision = db.scalar(
            select(MainDocumentSectionVersion.id).where(MainDocumentSectionVersion.version_hash == candidate)
        )
        if collision is None:
            return candidate
        attempt += 1


def merge_draft(draft_id: str, merge_mode: str, db: Session, user_id: str) -> MergeEvent:
    """Merge an approved draft into a new immutable section version."""
    draft = db.get(Draft, draft_id)
    if draft is None:
        raise MergeServiceError("Draft not found")

    if draft.status != DraftStatus.approved:
        raise MergeServiceError("Only approved drafts can be merged")

    mode = MergeMode(merge_mode)

    review_decision = db.scalar(
        select(ReviewDecision)
        .where(
            ReviewDecision.draft_id == draft.id,
            ReviewDecision.action == ReviewAction.approve,
        )
        .order_by(ReviewDecision.decided_at.desc())
    )
    if review_decision is None:
        raise MergeServiceError("Approved review decision not found")
    if review_decision.approved_snapshot_hash is None or review_decision.approved_target_section_version_hash is None:
        raise MergeServiceError("Approved review decision is missing approval hashes")

    main_document = db.scalar(select(MainDocument).where(MainDocument.project_id == draft.project_id))
    if main_document is None:
        raise MergeServiceError("Main document not found")

    section = _resolve_or_create_section(
        db=db,
        main_document_id=main_document.id,
        target_section_id=draft.target_section_id,
    )

    current_version = db.scalar(
        select(MainDocumentSectionVersion)
        .where(MainDocumentSectionVersion.main_document_section_id == section.id)
        .order_by(MainDocumentSectionVersion.version_number.desc())
    )

    current_content = current_version.content_markdown if current_version is not None else ""
    merged_content = apply_merge(draft.content_markdown, current_content, mode.value)
    next_version_number = (current_version.version_number if current_version is not None else 0) + 1
    merged_hash = generate_version_hash(
        db=db,
        content_markdown=merged_content,
        main_document_section_id=section.id,
        version_number=next_version_number,
    )

    section_version = MainDocumentSectionVersion(
        id=str(uuid.uuid4()),
        main_document_section_id=section.id,
        version_number=next_version_number,
        version_hash=merged_hash,
        content_markdown=merged_content,
        created_by_user_id=user_id,
    )
    db.add(section_version)
    db.flush()

    merge_event = MergeEvent(
        id=str(uuid.uuid4()),
        project_id=draft.project_id,
        draft_id=draft.id,
        review_decision_id=review_decision.id,
        resulting_section_version_id=section_version.id,
        merge_mode=mode,
        merged_snapshot_hash=review_decision.approved_snapshot_hash,
        target_section_version_hash=review_decision.approved_target_section_version_hash,
        target_section_id=draft.target_section_id,
        draft_author_user_id=draft.author_user_id,
        reviewer_user_id=review_decision.reviewer_user_id,
        merged_by_user_id=user_id,
    )
    db.add(merge_event)
    db.flush()

    draft_citations = db.scalars(select(DraftCitation).where(DraftCitation.draft_id == draft.id)).all()
    for citation in draft_citations:
        db.add(
            MergeEventCitation(
                id=str(uuid.uuid4()),
                merge_event_id=merge_event.id,
                source_document_version_id=citation.source_document_version_id,
                chunk_id=citation.chunk_id,
                excerpt=citation.excerpt,
                locator_metadata=citation.locator_metadata,
            )
        )

    db.add(
        MergeChangeSummary(
            id=str(uuid.uuid4()),
            merge_event_id=merge_event.id,
            summary_markdown=_build_simple_diff_summary(before=current_content, after=merged_content),
        )
    )

    draft.status = DraftStatus.merged
    db.add(draft)
    db.flush()
    return merge_event
