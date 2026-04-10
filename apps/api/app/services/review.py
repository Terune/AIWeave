"""Review workflow domain helpers."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import object_session

from app.models.domain import Draft, MainDocument, MainDocumentSection, MainDocumentSectionVersion, ProjectMembership


def _resolve_current_target_section_version_hash(draft: Draft) -> str | None:
    session = object_session(draft)
    if session is None:
        raise ValueError("Draft is not attached to a database session")

    section = session.scalar(
        select(MainDocumentSection)
        .join(MainDocument, MainDocument.id == MainDocumentSection.main_document_id)
        .where(
            MainDocument.project_id == draft.project_id,
            MainDocumentSection.section_id == draft.target_section_id,
        )
    )
    if section is None:
        return None

    return session.scalar(
        select(MainDocumentSectionVersion.version_hash)
        .where(MainDocumentSectionVersion.main_document_section_id == section.id)
        .order_by(MainDocumentSectionVersion.version_number.desc())
        .limit(1)
    )


def validate_draft_unchanged(draft: Draft) -> bool:
    session = object_session(draft)
    if session is None:
        raise ValueError("Draft is not attached to a database session")

    latest_hashes = session.execute(
        select(Draft.snapshot_hash, Draft.target_section_version_hash).where(Draft.id == draft.id)
    ).one_or_none()
    if latest_hashes is None:
        return False

    latest_snapshot_hash, latest_target_section_version_hash = latest_hashes
    current_target_section_version_hash = _resolve_current_target_section_version_hash(draft)

    snapshot_matches = latest_snapshot_hash == draft.snapshot_hash
    stored_target_hash_matches = latest_target_section_version_hash == draft.target_section_version_hash
    section_version_matches = current_target_section_version_hash == draft.target_section_version_hash
    return snapshot_matches and stored_target_hash_matches and section_version_matches


def can_review(draft: Draft, user_id: str) -> bool:
    session = object_session(draft)
    if session is None:
        raise ValueError("Draft is not attached to a database session")

    if draft.author_user_id == user_id:
        return False

    membership = session.scalar(
        select(ProjectMembership.id).where(
            ProjectMembership.project_id == draft.project_id,
            ProjectMembership.user_id == user_id,
        )
    )
    return membership is not None
