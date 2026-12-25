"""Add admin account expiry and expiry-owned disable state.

Revision ID: 3d9f6b2a1c80
Revises: 2c8e7a1d9b40
"""
from alembic import op
import sqlalchemy as sa

revision = "3d9f6b2a1c80"
down_revision = "2c8e7a1d9b40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("admins") as batch_op:
        batch_op.add_column(sa.Column("validity_started_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True))
        batch_op.add_column(sa.Column("expiry_disabled", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    with op.batch_alter_table("admins") as batch_op:
        batch_op.drop_column("expiry_disabled")
        batch_op.drop_column("expires_at")
        batch_op.drop_column("validity_started_at")
