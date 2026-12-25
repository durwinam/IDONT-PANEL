"""persist fractional weighted user traffic across collection intervals

Revision ID: f1a6c9d2e840
Revises: e7c4a91d2b60
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa

revision = "f1a6c9d2e840"
down_revision = "e7c4a91d2b60"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "node_user_usage_fractions",
        sa.Column("id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("node_id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), sa.ForeignKey("nodes.id", ondelete="CASCADE"), nullable=False),
        sa.Column("fraction", sa.Float(), server_default="0.0", nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("user_id", "node_id", name="uq_node_user_usage_fraction_user_node"),
    )
    op.create_index("ix_node_user_usage_fractions_node_id", "node_user_usage_fractions", ["node_id"])


def downgrade():
    op.drop_index("ix_node_user_usage_fractions_node_id", table_name="node_user_usage_fractions")
    op.drop_table("node_user_usage_fractions")
