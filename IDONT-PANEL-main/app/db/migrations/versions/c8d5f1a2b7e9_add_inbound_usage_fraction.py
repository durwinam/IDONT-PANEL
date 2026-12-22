"""Preserve fractional per-inbound coefficient accounting."""

from alembic import op
import sqlalchemy as sa

revision = "c8d5f1a2b7e9"
down_revision = "b7e4c1a9d2f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "node_inbound_policies",
        sa.Column("usage_fraction", sa.Float(), server_default="0.0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("node_inbound_policies", "usage_fraction")
