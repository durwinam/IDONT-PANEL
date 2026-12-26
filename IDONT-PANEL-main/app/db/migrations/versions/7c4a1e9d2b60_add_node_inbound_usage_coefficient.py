"""add exact per-user per-inbound usage coefficients"""
from alembic import op
import sqlalchemy as sa

revision = "7c4a1e9d2b60"
down_revision = "6a2c9f1e8b40"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "node_inbound_policies",
        sa.Column("usage_coefficient", sa.Float(), server_default="1.0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("node_inbound_policies", "usage_coefficient")
