"""Add per-node inbound quota and enablement policies.

Revision ID: 5b1d8f3a6c20
Revises: 4e7c2a9d1f63
"""
from alembic import op
import sqlalchemy as sa

from app.db.compiles_types import CaseSensitiveString, SqliteCompatibleBigInteger

revision = "5b1d8f3a6c20"
down_revision = "4e7c2a9d1f63"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "node_inbound_policies",
        sa.Column("id", SqliteCompatibleBigInteger(), autoincrement=True, nullable=False),
        sa.Column("node_id", SqliteCompatibleBigInteger(), nullable=False),
        sa.Column("inbound_tag", CaseSensitiveString(length=256), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("quota_bytes", sa.BigInteger(), nullable=True),
        sa.Column("used_bytes", sa.BigInteger(), server_default="0", nullable=False),
        sa.Column("quota_reached", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("sync_pending", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["node_id"], ["nodes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("node_id", "inbound_tag", name="uq_node_inbound_policies_node_tag"),
    )
    op.create_index("ix_node_inbound_policies_sync_pending", "node_inbound_policies", ["sync_pending"])


def downgrade() -> None:
    op.drop_index("ix_node_inbound_policies_sync_pending", table_name="node_inbound_policies")
    op.drop_table("node_inbound_policies")
