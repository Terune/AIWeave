"""Add document-scoped access grants and persisted storage-root setting.

Revision ID: 20260409_0003
Revises: 20260409_0002
Create Date: 2026-04-09
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM as PGEnum

revision = "20260409_0003"
down_revision = "20260409_0002"
branch_labels = None
depends_on = None


document_access_role_enum = PGEnum("viewer", "editor", name="document_access_role")
document_access_role_column_enum = PGEnum(
    "viewer",
    "editor",
    name="document_access_role",
    create_type=False,
)


def upgrade() -> None:
    document_access_role_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "main_document_access_grants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("main_document_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("access_role", document_access_role_column_enum, nullable=False, server_default="viewer"),
        sa.Column("granted_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["main_document_id"], ["main_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("main_document_id", "user_id", name="uq_main_document_access_grant_document_user"),
    )

    op.create_table(
        "source_document_access_grants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("source_document_id", sa.String(length=36), nullable=False),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("access_role", document_access_role_column_enum, nullable=False, server_default="viewer"),
        sa.Column("granted_by_user_id", sa.String(length=36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["granted_by_user_id"], ["users.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["source_document_id"], ["source_documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_document_id", "user_id", name="uq_source_document_access_grant_document_user"),
    )

    op.create_table(
        "storage_root_settings",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("setting_key", sa.String(length=64), nullable=False),
        sa.Column("storage_root_path", sa.String(length=1024), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("updated_by_user_id", sa.String(length=36), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["updated_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("setting_key", name="uq_storage_root_setting_key"),
    )


def downgrade() -> None:
    op.drop_table("storage_root_settings")
    op.drop_table("source_document_access_grants")
    op.drop_table("main_document_access_grants")
    document_access_role_enum.drop(op.get_bind(), checkfirst=True)
