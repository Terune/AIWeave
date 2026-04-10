"""Add explicit revert-proposal support on drafts.

Revision ID: 20260409_0004
Revises: 20260409_0003
Create Date: 2026-04-09
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "20260409_0004"
down_revision = "20260409_0003"
branch_labels = None
depends_on = None


draft_intent_enum = sa.Enum("content_change", "revert_restore", name="draft_intent")


def upgrade() -> None:
    draft_intent_enum.create(op.get_bind(), checkfirst=True)

    op.add_column(
        "drafts",
        sa.Column("draft_intent", draft_intent_enum, nullable=False, server_default="content_change"),
    )
    op.add_column(
        "drafts",
        sa.Column("restore_section_version_id", sa.String(length=36), nullable=True),
    )
    op.create_foreign_key(
        "fk_draft_restore_section_version",
        "drafts",
        "main_document_section_versions",
        ["restore_section_version_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_draft_revert_requires_restore_section_version",
        "drafts",
        "draft_intent != 'revert_restore' OR restore_section_version_id IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint("ck_draft_revert_requires_restore_section_version", "drafts", type_="check")
    op.drop_constraint("fk_draft_restore_section_version", "drafts", type_="foreignkey")
    op.drop_column("drafts", "restore_section_version_id")
    op.drop_column("drafts", "draft_intent")
    draft_intent_enum.drop(op.get_bind(), checkfirst=True)
