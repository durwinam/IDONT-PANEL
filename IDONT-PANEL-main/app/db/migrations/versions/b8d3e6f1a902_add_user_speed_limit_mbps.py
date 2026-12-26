"""add per-user speed limit setting

Revision ID: b8d3e6f1a902
Revises: a7c9e2f4b6d8
Create Date: 2026-12-10

"""
from alembic import op
import sqlalchemy as sa

revision = "b8d3e6f1a902"
down_revision = "a7c9e2f4b6d8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("speed_limit_mbps", sa.Float(), nullable=False, server_default=sa.text("0")),
    )


def downgrade() -> None:
    op.drop_column("users", "speed_limit_mbps")
