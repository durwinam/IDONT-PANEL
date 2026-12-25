"""Add per-admin My Hosts feature toggle.

Revision ID: e31c7a9b5d42
Revises: 1a9c7e4d2b60
"""
from alembic import op
import sqlalchemy as sa

revision = "e31c7a9b5d42"
down_revision = "1a9c7e4d2b60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "admins",
        sa.Column("my_hosts_enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade() -> None:
    op.drop_column("admins", "my_hosts_enabled")
