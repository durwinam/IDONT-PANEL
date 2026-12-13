"""Add durable per-inbound usage history and cumulative counter snapshots.

Revision ID: 2c8e7a1d9b40
Revises: 1a2b3c4d5e6f
Create Date: 2026-12-06 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa

from app.db.compiles_types import CaseSensitiveString, SqliteCompatibleBigInteger

revision = "2c8e7a1d9b40"
down_revision = "1a2b3c4d5e6f"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "node_inbound_usages",
        sa.Column("id", SqliteCompatibleBigInteger(), autoincrement=True, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("node_id", SqliteCompatibleBigInteger(), nullable=False),
        sa.Column("inbound_tag", CaseSensitiveString(length=256), nullable=False),
        sa.Column("uplink", sa.BigInteger(), nullable=False),
        sa.Column("downlink", sa.BigInteger(), nullable=False),
        sa.ForeignKeyConstraint(
            ["node_id"], ["nodes.id"], name=op.f("fk_node_inbound_usages_node_id_nodes"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_node_inbound_usages")),
        sa.UniqueConstraint(
            "created_at", "node_id", "inbound_tag", name=op.f("uq_node_inbound_usages_created_at")
        ),
    )
    op.create_index("ix_node_inbound_usages_node_id_created_at", "node_inbound_usages", ["node_id", "created_at"])
    op.create_index("ix_node_inbound_usages_created_at", "node_inbound_usages", ["created_at"])

    op.create_table(
        "node_inbound_counter_snapshots",
        sa.Column("id", SqliteCompatibleBigInteger(), autoincrement=True, nullable=False),
        sa.Column("node_id", SqliteCompatibleBigInteger(), nullable=False),
        sa.Column("inbound_tag", CaseSensitiveString(length=256), nullable=False),
        sa.Column("uplink", sa.BigInteger(), nullable=False),
        sa.Column("downlink", sa.BigInteger(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["node_id"], ["nodes.id"], name=op.f("fk_node_inbound_counter_snapshots_node_id_nodes"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_node_inbound_counter_snapshots")),
        sa.UniqueConstraint("node_id", "inbound_tag", name=op.f("uq_node_inbound_counter_snapshots_node_id")),
    )


def downgrade() -> None:
    op.drop_table("node_inbound_counter_snapshots")
    op.drop_table("node_inbound_usages")
