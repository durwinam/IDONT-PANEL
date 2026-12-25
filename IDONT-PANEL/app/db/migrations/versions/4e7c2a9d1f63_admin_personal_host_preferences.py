"""Add per-admin display-only host preferences.

Revision ID: 4e7c2a9d1f63
Revises: 3d9f6b2a1c80
"""
from alembic import op
import sqlalchemy as sa

from app.db.compiles_types import SqliteCompatibleBigInteger

revision = "4e7c2a9d1f63"
down_revision = "3d9f6b2a1c80"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_host_preferences",
        sa.Column("id", SqliteCompatibleBigInteger(), autoincrement=True, nullable=False),
        sa.Column("admin_id", SqliteCompatibleBigInteger(), nullable=False),
        sa.Column("host_id", SqliteCompatibleBigInteger(), nullable=False),
        sa.Column("custom_remark", sa.String(length=256), nullable=True),
        sa.Column("custom_priority", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["admin_id"], ["admins.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["host_id"], ["hosts.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("admin_id", "host_id", name="uq_admin_host_preferences_admin_host"),
    )
    op.create_index("ix_admin_host_preferences_admin_id", "admin_host_preferences", ["admin_id"])


def downgrade() -> None:
    op.drop_index("ix_admin_host_preferences_admin_id", table_name="admin_host_preferences")
    op.drop_table("admin_host_preferences")
