"""add durable admin audit log

Revision ID: c18a7d2f9b41
Revises: 9c4e7a1d2f60
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "c18a7d2f9b41"
down_revision = "9c4e7a1d2f60"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "admin_audit_logs",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("admin_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"),
                  sa.ForeignKey("admins.id", ondelete="SET NULL"), nullable=True),
        sa.Column("admin_username", sa.String(length=34), nullable=False, server_default="system"),
        sa.Column("action", sa.String(length=96), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=False, server_default="system"),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column("details", sa.JSON().with_variant(postgresql.JSONB(none_as_null=True), "postgresql"), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=False, server_default="Unknown"),
        sa.Column("success", sa.Boolean(), nullable=False, server_default=sa.true()),
    )
    op.create_index("ix_admin_audit_logs_admin_created", "admin_audit_logs", ["admin_id", "created_at"])
    op.create_index("ix_admin_audit_logs_created", "admin_audit_logs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_admin_audit_logs_created", table_name="admin_audit_logs")
    op.drop_index("ix_admin_audit_logs_admin_created", table_name="admin_audit_logs")
    op.drop_table("admin_audit_logs")
