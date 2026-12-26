"""add admin login history

Revision ID: ca31d7e9b420
Revises: b8d3e6f1a902
Create Date: 2026-12-10
"""
from alembic import op
import sqlalchemy as sa

revision = "ca31d7e9b420"
down_revision = "b8d3e6f1a902"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_login_history",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("admin_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("admins.id", ondelete="CASCADE"), nullable=False),
        sa.Column("ip_address", sa.String(length=45), nullable=False, server_default="Unknown"),
        sa.Column("device", sa.String(length=128), nullable=False, server_default="Unknown"),
        sa.Column("browser", sa.String(length=128), nullable=False, server_default="Unknown"),
    )
    op.create_index("ix_admin_login_history_admin_created", "admin_login_history", ["admin_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_admin_login_history_admin_created", table_name="admin_login_history")
    op.drop_table("admin_login_history")
