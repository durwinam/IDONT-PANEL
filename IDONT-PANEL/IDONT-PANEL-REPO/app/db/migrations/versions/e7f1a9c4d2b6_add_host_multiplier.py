"""Add persisted per-Host multiplier setting.

Revision ID: e7f1a9c4d2b6
Revises: d9e4f7a2c105
Create Date: 2026-12-10
"""
from alembic import op
import sqlalchemy as sa

revision = "e7f1a9c4d2b6"
down_revision = "d9e4f7a2c105"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hosts") as batch_op:
        batch_op.add_column(sa.Column("multiplier", sa.Float(), nullable=False, server_default="1.0"))


def downgrade() -> None:
    with op.batch_alter_table("hosts") as batch_op:
        batch_op.drop_column("multiplier")
