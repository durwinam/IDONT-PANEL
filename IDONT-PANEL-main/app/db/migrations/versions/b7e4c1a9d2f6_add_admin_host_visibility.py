"""Add per-admin host visibility for dedicated subscription hosts.

Revision ID: b7e4c1a9d2f6
Revises: e63a0f4c9d21
"""
from alembic import op
import sqlalchemy as sa

revision = "b7e4c1a9d2f6"
down_revision = "e63a0f4c9d21"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "admin_host_preferences",
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("admin_host_preferences", "is_enabled")
