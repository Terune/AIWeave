"""Create core domain schema for collaborative workspace.

Revision ID: 20260409_0002
Revises: 20260409_0001
Create Date: 2026-04-09
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20260409_0002"
down_revision = "20260409_0001"
branch_labels = None
depends_on = None


membership_role_enum = sa.Enum("owner", "member", name="membership_role")
interaction_message_role_enum = sa.Enum("user", "assistant", "system", name="interaction_message_role")
source_kind_enum = sa.Enum("pdf", "md", "txt", name="source_kind")
ingestion_status_enum = sa.Enum(
    "uploaded",
    "parsing",
    "chunked",
    "embedded",
    "indexed",
    "ready",
    "failed",
    name="ingestion_status",
)
draft_status_enum = sa.Enum("pending", "approved", "rejected", "stale", "merged", name="draft_status")
review_action_enum = sa.Enum("approve", "reject", name="review_action")
merge_mode_enum = sa.Enum("append", "replace", name="merge_mode")
export_artifact_type_enum = sa.Enum("markdown", "pdf", "doc", name="export_artifact_type")
export_status_enum = sa.Enum("queued", "processing", "ready", "failed", name="export_status")
ingestion_job_status_enum = sa.Enum(
    "uploaded",
    "parsing",
    "chunked",
    "embedded",
    "indexed",
    "ready",
    "failed",
    name="ingestion_job_status",
)


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("normalized_email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=255), nullable=False),
        sa.Column("avatar_url", sa.String(length=1024), nullable=True),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("normalized_email"),
    )

    op.create_table(
        "projects",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )

    op.create_table(
        "auth_identities",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("provider", sa.String(length=32), nullable=False),
        sa.Column("provider_subject", sa.String(length=255), nullable=False),
        sa.Column("provider_email", sa.String(length=320), nullable=False),
        sa.Column("normalized_email", sa.String(length=320), nullable=False),
        sa.Column("is_email_verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("provider", "provider_subject", name="uq_auth_identity_provider_subject"),
    )

    op.create_table(
        "project_memberships",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("role", membership_role_enum, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", "user_id", name="uq_project_membership_project_user"),
    )

    op.create_table(
        "main_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("ask_ai_model_key", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("project_id", name="uq_main_document_project"),
    )

    op.create_table(
        "main_document_sections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("main_document_id", sa.String(length=36), nullable=False),
        sa.Column("section_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["main_document_id"], ["main_documents.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("main_document_id", "display_order", name="uq_main_doc_section_display_order"),
        sa.UniqueConstraint("main_document_id", "section_id", name="uq_main_doc_section_stable_id"),
    )

    op.create_table(
        "main_document_section_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("main_document_section_id", sa.String(length=36), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("version_hash", sa.String(length=64), nullable=False),
        sa.Column("content_markdown", sa.Text(), nullable=False),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["main_document_section_id"], ["main_document_sections.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("main_document_section_id", "version_number", name="uq_section_version_number"),
        sa.UniqueConstraint("version_hash", name="uq_section_version_hash"),
    )

    op.create_table(
        "private_interaction_threads",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("target_section_id", sa.String(length=64), nullable=False),
        sa.Column("quoted_snippet_text", sa.Text(), nullable=True),
        sa.Column("quoted_snippet_locator", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "private_interaction_messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("thread_id", sa.String(length=36), nullable=False),
        sa.Column("role", interaction_message_role_enum, nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["thread_id"], ["private_interaction_threads.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "source_documents",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("source_kind", source_kind_enum, nullable=False),
        sa.Column("is_archived", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "source_document_versions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_document_id", sa.String(length=36), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(length=1024), nullable=False),
        sa.Column("file_hash", sa.String(length=128), nullable=False),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("mime_type", sa.String(length=255), nullable=False),
        sa.Column("uploader_user_id", sa.String(length=36), nullable=False),
        sa.Column("is_immutable", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("ingest_status", ingestion_status_enum, nullable=False, server_default="uploaded"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("is_immutable = true", name="ck_source_document_version_immutable"),
        sa.CheckConstraint("version_number > 0", name="ck_source_document_version_positive"),
        sa.ForeignKeyConstraint(["source_document_id"], ["source_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploader_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_document_id", "version_number", name="uq_source_document_version_number"),
    )

    op.create_table(
        "source_chunks",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_document_version_id", sa.String(length=36), nullable=False),
        sa.Column("chunk_id", sa.String(length=64), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("locator_metadata", sa.JSON(), nullable=True),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_document_version_id"], ["source_document_versions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_document_version_id", "chunk_id", name="uq_source_chunk_chunk_id"),
        sa.UniqueConstraint("source_document_version_id", "chunk_index", name="uq_source_chunk_chunk_index"),
    )

    op.create_table(
        "drafts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("author_user_id", sa.String(length=36), nullable=False),
        sa.Column("target_section_id", sa.String(length=64), nullable=False),
        sa.Column("status", draft_status_enum, nullable=False, server_default="pending"),
        sa.Column("content_markdown", sa.Text(), nullable=False),
        sa.Column("snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("target_section_version_hash", sa.String(length=64), nullable=True),
        sa.Column("private_interaction_thread_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["author_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["private_interaction_thread_id"], ["private_interaction_threads.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "draft_rationale_notes",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("draft_id", sa.String(length=36), nullable=False),
        sa.Column("note_markdown", sa.Text(), nullable=False),
        sa.Column("generated_from_thread_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["draft_id"], ["drafts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["generated_from_thread_id"], ["private_interaction_threads.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "draft_citations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("draft_id", sa.String(length=36), nullable=False),
        sa.Column("source_document_version_id", sa.String(length=36), nullable=False),
        sa.Column("chunk_id", sa.String(length=64), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("locator_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["draft_id"], ["drafts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["source_document_version_id", "chunk_id"],
            ["source_chunks.source_document_version_id", "source_chunks.chunk_id"],
            name="fk_draft_citation_chunk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["source_document_version_id"], ["source_document_versions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "review_decisions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("draft_id", sa.String(length=36), nullable=False),
        sa.Column("reviewer_user_id", sa.String(length=36), nullable=False),
        sa.Column("action", review_action_enum, nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("approved_snapshot_hash", sa.String(length=64), nullable=True),
        sa.Column("approved_target_section_version_hash", sa.String(length=64), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "action = 'reject' OR (approved_snapshot_hash IS NOT NULL AND approved_target_section_version_hash IS NOT NULL)",
            name="ck_review_decision_approval_requires_hashes",
        ),
        sa.ForeignKeyConstraint(["draft_id"], ["drafts.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "merge_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("draft_id", sa.String(length=36), nullable=False),
        sa.Column("review_decision_id", sa.String(length=36), nullable=False),
        sa.Column("resulting_section_version_id", sa.String(length=36), nullable=False),
        sa.Column("merge_mode", merge_mode_enum, nullable=False),
        sa.Column("merged_snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("target_section_version_hash", sa.String(length=64), nullable=False),
        sa.Column("target_section_id", sa.String(length=64), nullable=False),
        sa.Column("draft_author_user_id", sa.String(length=36), nullable=False),
        sa.Column("reviewer_user_id", sa.String(length=36), nullable=False),
        sa.Column("merged_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("merged_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["draft_author_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["draft_id"], ["drafts.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["merged_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resulting_section_version_id"], ["main_document_section_versions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["review_decision_id"], ["review_decisions.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["reviewer_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("review_decision_id", name="uq_merge_event_review_decision"),
        sa.UniqueConstraint("resulting_section_version_id"),
        sa.UniqueConstraint("draft_id", "merged_snapshot_hash", name="uq_merge_event_draft_snapshot_once"),
    )

    op.create_table(
        "merge_event_citations",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merge_event_id", sa.String(length=36), nullable=False),
        sa.Column("source_document_version_id", sa.String(length=36), nullable=False),
        sa.Column("chunk_id", sa.String(length=64), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("locator_metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["merge_event_id"], ["merge_events.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["source_document_version_id", "chunk_id"],
            ["source_chunks.source_document_version_id", "source_chunks.chunk_id"],
            name="fk_merge_citation_chunk",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["source_document_version_id"], ["source_document_versions.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "merge_change_summaries",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("merge_event_id", sa.String(length=36), nullable=False),
        sa.Column("summary_markdown", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["merge_event_id"], ["merge_events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("merge_event_id", name="uq_merge_change_summary_event"),
    )

    op.create_table(
        "user_llm_provider_connections",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("connection_label", sa.String(length=120), nullable=False),
        sa.Column("encrypted_credentials", sa.Text(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "provider_key", "connection_label", name="uq_provider_connection_user_provider_label"),
    )

    op.create_table(
        "user_ask_ai_preferences",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("provider_key", sa.String(length=64), nullable=False),
        sa.Column("model_key", sa.String(length=120), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", name="uq_user_ask_ai_preference_user"),
    )

    op.create_table(
        "retrieval_configs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("main_document_id", sa.String(length=36), nullable=False),
        sa.Column("top_k", sa.Integer(), nullable=False, server_default="8"),
        sa.Column("score_threshold", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_chunks", sa.Integer(), nullable=False, server_default="12"),
        sa.Column("updated_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["main_document_id"], ["main_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("main_document_id", name="uq_retrieval_config_main_document"),
        sa.UniqueConstraint("project_id", name="uq_retrieval_config_project"),
    )

    op.create_table(
        "export_artifacts",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("artifact_type", export_artifact_type_enum, nullable=False),
        sa.Column("status", export_status_enum, nullable=False, server_default="queued"),
        sa.Column("storage_path", sa.String(length=1024), nullable=True),
        sa.Column("requested_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["requested_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "ingestion_jobs",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("project_id", sa.String(length=36), nullable=False),
        sa.Column("source_document_version_id", sa.String(length=36), nullable=False),
        sa.Column("triggered_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("status", ingestion_job_status_enum, nullable=False, server_default="uploaded"),
        sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("attempt_number > 0", name="ck_ingestion_job_attempt_positive"),
        sa.ForeignKeyConstraint(["project_id"], ["projects.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["source_document_version_id"], ["source_document_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["triggered_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_document_version_id", "attempt_number", name="uq_ingestion_job_source_attempt"),
    )


def downgrade() -> None:
    op.drop_table("ingestion_jobs")
    op.drop_table("export_artifacts")
    op.drop_table("retrieval_configs")
    op.drop_table("user_ask_ai_preferences")
    op.drop_table("user_llm_provider_connections")
    op.drop_table("merge_change_summaries")
    op.drop_table("merge_event_citations")
    op.drop_table("merge_events")
    op.drop_table("review_decisions")
    op.drop_table("draft_citations")
    op.drop_table("draft_rationale_notes")
    op.drop_table("drafts")
    op.drop_table("source_chunks")
    op.drop_table("source_document_versions")
    op.drop_table("source_documents")
    op.drop_table("private_interaction_messages")
    op.drop_table("private_interaction_threads")
    op.drop_table("main_document_section_versions")
    op.drop_table("main_document_sections")
    op.drop_table("main_documents")
    op.drop_table("project_memberships")
    op.drop_table("auth_identities")
    op.drop_table("projects")
    op.drop_table("users")

    ingestion_job_status_enum.drop(op.get_bind(), checkfirst=True)
    export_status_enum.drop(op.get_bind(), checkfirst=True)
    export_artifact_type_enum.drop(op.get_bind(), checkfirst=True)
    merge_mode_enum.drop(op.get_bind(), checkfirst=True)
    review_action_enum.drop(op.get_bind(), checkfirst=True)
    draft_status_enum.drop(op.get_bind(), checkfirst=True)
    ingestion_status_enum.drop(op.get_bind(), checkfirst=True)
    source_kind_enum.drop(op.get_bind(), checkfirst=True)
    interaction_message_role_enum.drop(op.get_bind(), checkfirst=True)
    membership_role_enum.drop(op.get_bind(), checkfirst=True)
