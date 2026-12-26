"""Add per-node WARP outbound profiles."""
from alembic import op
import sqlalchemy as sa

from app.db.compiles_types import CaseSensitiveString, SqliteCompatibleBigInteger

revision = "6a2c9f1e8b40"
down_revision = "5b1d8f3a6c20"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "node_warp_profiles",
        sa.Column("id", SqliteCompatibleBigInteger(), autoincrement=True, nullable=False),
        sa.Column("node_id", SqliteCompatibleBigInteger(), nullable=False),
        sa.Column("tag", CaseSensitiveString(length=128), nullable=False),
        sa.Column("inbound_tags", sa.JSON(), nullable=False),
        sa.Column("outbound_config", sa.JSON(), nullable=False),
        sa.Column("enabled", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["node_id"], ["nodes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("node_id", "tag", name="uq_node_warp_profiles_node_tag"),
    )
    op.create_index("ix_node_warp_profiles_node_enabled", "node_warp_profiles", ["node_id", "enabled"])


def downgrade() -> None:
    op.drop_index("ix_node_warp_profiles_node_enabled", table_name="node_warp_profiles")
    op.drop_table("node_warp_profiles")
