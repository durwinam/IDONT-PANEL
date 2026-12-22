"""Persist last successful Node heartbeat and Panel-to-Node latency.

Revision ID: 1a9c7e4d2b60
Revises: 0f8a6c2d9e41
"""
from alembic import op
import sqlalchemy as sa

revision = "1a9c7e4d2b60"
down_revision = "0f8a6c2d9e41"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("nodes", sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("nodes", sa.Column("last_latency_ms", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("nodes", "last_latency_ms")
    op.drop_column("nodes", "last_seen_at")
