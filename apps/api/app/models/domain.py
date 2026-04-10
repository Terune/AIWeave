"""Core domain schema models for Task 3."""

from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(tz=timezone.utc)


PREDEFINED_MAIN_DOCUMENT_SECTIONS = (
    ("overview", "Overview", 1),
    ("background", "Background", 2),
    ("key-findings", "Key Findings", 3),
    ("ideas-discussion", "Ideas Discussion", 4),
    ("conclusion", "Conclusion", 5),
)


class MembershipRole(str, enum.Enum):
    owner = "owner"
    member = "member"


class DocumentAccessRole(str, enum.Enum):
    viewer = "viewer"
    editor = "editor"


class InteractionMessageRole(str, enum.Enum):
    user = "user"
    assistant = "assistant"
    system = "system"


class SourceKind(str, enum.Enum):
    pdf = "pdf"
    md = "md"
    txt = "txt"


class IngestionStatus(str, enum.Enum):
    uploaded = "uploaded"
    parsing = "parsing"
    chunked = "chunked"
    embedded = "embedded"
    indexed = "indexed"
    ready = "ready"
    failed = "failed"


class DraftStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    stale = "stale"
    merged = "merged"


class DraftIntent(str, enum.Enum):
    content_change = "content_change"
    revert_restore = "revert_restore"


class ReviewAction(str, enum.Enum):
    approve = "approve"
    reject = "reject"


class MergeMode(str, enum.Enum):
    append = "append"
    replace = "replace"


class ExportArtifactType(str, enum.Enum):
    markdown = "markdown"
    pdf = "pdf"
    doc = "doc"


class ExportStatus(str, enum.Enum):
    queued = "queued"
    processing = "processing"
    ready = "ready"
    failed = "failed"


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    normalized_email: Mapped[str] = mapped_column(String(320), nullable=False, unique=True)
    display_name: Mapped[str] = mapped_column(String(255), nullable=False)
    avatar_url: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class AuthIdentity(Base):
    __tablename__ = "auth_identities"
    __table_args__ = (
        UniqueConstraint("provider", "provider_subject", name="uq_auth_identity_provider_subject"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_subject: Mapped[str] = mapped_column(String(255), nullable=False)
    provider_email: Mapped[str] = mapped_column(String(320), nullable=False)
    normalized_email: Mapped[str] = mapped_column(String(320), nullable=False)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped[User] = relationship("User")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ProjectMembership(Base):
    __tablename__ = "project_memberships"
    __table_args__ = (
        UniqueConstraint("project_id", "user_id", name="uq_project_membership_project_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    role: Mapped[MembershipRole] = mapped_column(Enum(MembershipRole, name="membership_role"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MainDocument(Base):
    __tablename__ = "main_documents"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_main_document_project"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    ask_ai_model_key: Mapped[str | None] = mapped_column(String(120), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class MainDocumentAccessGrant(Base):
    __tablename__ = "main_document_access_grants"
    __table_args__ = (
        UniqueConstraint("main_document_id", "user_id", name="uq_main_document_access_grant_document_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    main_document_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("main_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    access_role: Mapped[DocumentAccessRole] = mapped_column(
        Enum(DocumentAccessRole, name="document_access_role"),
        nullable=False,
        default=DocumentAccessRole.viewer,
    )
    granted_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MainDocumentSection(Base):
    __tablename__ = "main_document_sections"
    __table_args__ = (
        UniqueConstraint("main_document_id", "section_id", name="uq_main_doc_section_stable_id"),
        UniqueConstraint("main_document_id", "display_order", name="uq_main_doc_section_display_order"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    main_document_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("main_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MainDocumentSectionVersion(Base):
    __tablename__ = "main_document_section_versions"
    __table_args__ = (
        UniqueConstraint("main_document_section_id", "version_number", name="uq_section_version_number"),
        UniqueConstraint("version_hash", name="uq_section_version_hash"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    main_document_section_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("main_document_sections.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    version_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PrivateInteractionThread(Base):
    __tablename__ = "private_interaction_threads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    quoted_snippet_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    quoted_snippet_locator: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PrivateInteractionMessage(Base):
    __tablename__ = "private_interaction_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    thread_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("private_interaction_threads.id", ondelete="CASCADE"),
        nullable=False,
    )
    role: Mapped[InteractionMessageRole] = mapped_column(Enum(InteractionMessageRole, name="interaction_message_role"), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SourceDocument(Base):
    __tablename__ = "source_documents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source_kind: Mapped[SourceKind] = mapped_column(Enum(SourceKind, name="source_kind"), nullable=False)
    is_archived: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SourceDocumentAccessGrant(Base):
    __tablename__ = "source_document_access_grants"
    __table_args__ = (
        UniqueConstraint("source_document_id", "user_id", name="uq_source_document_access_grant_document_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_document_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    access_role: Mapped[DocumentAccessRole] = mapped_column(
        Enum(DocumentAccessRole, name="document_access_role"),
        nullable=False,
        default=DocumentAccessRole.viewer,
    )
    granted_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SourceDocumentVersion(Base):
    __tablename__ = "source_document_versions"
    __table_args__ = (
        UniqueConstraint("source_document_id", "version_number", name="uq_source_document_version_number"),
        CheckConstraint("version_number > 0", name="ck_source_document_version_positive"),
        CheckConstraint("is_immutable = true", name="ck_source_document_version_immutable"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_document_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    file_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(255), nullable=False)
    uploader_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    is_immutable: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    ingest_status: Mapped[IngestionStatus] = mapped_column(Enum(IngestionStatus, name="ingestion_status"), nullable=False, default=IngestionStatus.uploaded)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SourceChunk(Base):
    __tablename__ = "source_chunks"
    __table_args__ = (
        UniqueConstraint("source_document_version_id", "chunk_id", name="uq_source_chunk_chunk_id"),
        UniqueConstraint("source_document_version_id", "chunk_index", name="uq_source_chunk_chunk_index"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    source_document_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_document_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_id: Mapped[str] = mapped_column(String(64), nullable=False)
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    locator_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Draft(Base):
    __tablename__ = "drafts"
    __table_args__ = (
        CheckConstraint(
            "draft_intent != 'revert_restore' OR restore_section_version_id IS NOT NULL",
            name="ck_draft_revert_requires_restore_section_version",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    author_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    target_section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    draft_intent: Mapped[DraftIntent] = mapped_column(
        Enum(DraftIntent, name="draft_intent"),
        nullable=False,
        default=DraftIntent.content_change,
    )
    status: Mapped[DraftStatus] = mapped_column(Enum(DraftStatus, name="draft_status"), nullable=False, default=DraftStatus.pending)
    content_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    target_section_version_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    restore_section_version_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("main_document_section_versions.id", ondelete="RESTRICT"),
        nullable=True,
    )
    private_interaction_thread_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("private_interaction_threads.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class DraftRationaleNote(Base):
    __tablename__ = "draft_rationale_notes"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    draft_id: Mapped[str] = mapped_column(String(36), ForeignKey("drafts.id", ondelete="CASCADE"), nullable=False)
    note_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    generated_from_thread_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("private_interaction_threads.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DraftCitation(Base):
    __tablename__ = "draft_citations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_document_version_id", "chunk_id"],
            ["source_chunks.source_document_version_id", "source_chunks.chunk_id"],
            name="fk_draft_citation_chunk",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    draft_id: Mapped[str] = mapped_column(String(36), ForeignKey("drafts.id", ondelete="CASCADE"), nullable=False)
    source_document_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_document_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    chunk_id: Mapped[str] = mapped_column(String(64), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    locator_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class ReviewDecision(Base):
    __tablename__ = "review_decisions"
    __table_args__ = (
        CheckConstraint(
            "action = 'reject' OR (approved_snapshot_hash IS NOT NULL AND approved_target_section_version_hash IS NOT NULL)",
            name="ck_review_decision_approval_requires_hashes",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    draft_id: Mapped[str] = mapped_column(String(36), ForeignKey("drafts.id", ondelete="CASCADE"), nullable=False)
    reviewer_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    action: Mapped[ReviewAction] = mapped_column(Enum(ReviewAction, name="review_action"), nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    approved_snapshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_target_section_version_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MergeEvent(Base):
    __tablename__ = "merge_events"
    __table_args__ = (
        UniqueConstraint("review_decision_id", name="uq_merge_event_review_decision"),
        UniqueConstraint("draft_id", "merged_snapshot_hash", name="uq_merge_event_draft_snapshot_once"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    draft_id: Mapped[str] = mapped_column(String(36), ForeignKey("drafts.id", ondelete="RESTRICT"), nullable=False)
    review_decision_id: Mapped[str] = mapped_column(String(36), ForeignKey("review_decisions.id", ondelete="RESTRICT"), nullable=False)
    resulting_section_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("main_document_section_versions.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
    )
    merge_mode: Mapped[MergeMode] = mapped_column(Enum(MergeMode, name="merge_mode"), nullable=False)
    merged_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    target_section_version_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    target_section_id: Mapped[str] = mapped_column(String(64), nullable=False)
    draft_author_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    reviewer_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    merged_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    merged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MergeEventCitation(Base):
    __tablename__ = "merge_event_citations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["source_document_version_id", "chunk_id"],
            ["source_chunks.source_document_version_id", "source_chunks.chunk_id"],
            name="fk_merge_citation_chunk",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    merge_event_id: Mapped[str] = mapped_column(String(36), ForeignKey("merge_events.id", ondelete="CASCADE"), nullable=False)
    source_document_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_document_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    chunk_id: Mapped[str] = mapped_column(String(64), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    locator_metadata: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class MergeChangeSummary(Base):
    __tablename__ = "merge_change_summaries"
    __table_args__ = (
        UniqueConstraint("merge_event_id", name="uq_merge_change_summary_event"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    merge_event_id: Mapped[str] = mapped_column(String(36), ForeignKey("merge_events.id", ondelete="CASCADE"), nullable=False)
    summary_markdown: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class UserLLMProviderConnection(Base):
    __tablename__ = "user_llm_provider_connections"
    __table_args__ = (
        UniqueConstraint("user_id", "provider_key", "connection_label", name="uq_provider_connection_user_provider_label"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    connection_label: Mapped[str] = mapped_column(String(120), nullable=False)
    encrypted_credentials: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class UserAskAIPreference(Base):
    __tablename__ = "user_ask_ai_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", name="uq_user_ask_ai_preference_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider_key: Mapped[str] = mapped_column(String(64), nullable=False)
    model_key: Mapped[str] = mapped_column(String(120), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class RetrievalConfig(Base):
    __tablename__ = "retrieval_configs"
    __table_args__ = (
        UniqueConstraint("project_id", name="uq_retrieval_config_project"),
        UniqueConstraint("main_document_id", name="uq_retrieval_config_main_document"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    main_document_id: Mapped[str] = mapped_column(String(36), ForeignKey("main_documents.id", ondelete="CASCADE"), nullable=False)
    top_k: Mapped[int] = mapped_column(Integer, nullable=False, default=8)
    score_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    max_chunks: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    updated_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class ExportArtifact(Base):
    __tablename__ = "export_artifacts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    artifact_type: Mapped[ExportArtifactType] = mapped_column(Enum(ExportArtifactType, name="export_artifact_type"), nullable=False)
    status: Mapped[ExportStatus] = mapped_column(Enum(ExportStatus, name="export_status"), nullable=False, default=ExportStatus.queued)
    storage_path: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    requested_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class IngestionJob(Base):
    __tablename__ = "ingestion_jobs"
    __table_args__ = (
        UniqueConstraint("source_document_version_id", "attempt_number", name="uq_ingestion_job_source_attempt"),
        CheckConstraint("attempt_number > 0", name="ck_ingestion_job_attempt_positive"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    project_id: Mapped[str] = mapped_column(String(36), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    source_document_version_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("source_document_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    triggered_by_user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    status: Mapped[IngestionStatus] = mapped_column(Enum(IngestionStatus, name="ingestion_job_status"), nullable=False, default=IngestionStatus.uploaded)
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class StorageRootSetting(Base):
    __tablename__ = "storage_root_settings"
    __table_args__ = (
        UniqueConstraint("setting_key", name="uq_storage_root_setting_key"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    setting_key: Mapped[str] = mapped_column(String(64), nullable=False, default="artifact_storage_root")
    storage_root_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_by_user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
