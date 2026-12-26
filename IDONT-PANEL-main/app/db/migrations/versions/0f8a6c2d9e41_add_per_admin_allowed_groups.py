"""Add per-admin allowed group restrictions.

Revision ID: 0f8a6c2d9e41
Revises: e7f1a9c4d2b6
"""
from alembic import op
import sqlalchemy as sa

revision = "0f8a6c2d9e41"
down_revision = "e7f1a9c4d2b6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("admins", sa.Column("allowed_group_ids", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("admins", "allowed_group_ids")
