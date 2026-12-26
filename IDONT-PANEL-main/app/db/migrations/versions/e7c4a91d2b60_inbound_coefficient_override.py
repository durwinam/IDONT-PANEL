"""add explicit per-inbound usage coefficient override flag

Revision ID: e7c4a91d2b60
Revises: d6f6a1b9c204
Create Date: 2026-12-09
"""
from alembic import op
import sqlalchemy as sa

revision = "e7c4a91d2b60"
down_revision = "d6f6a1b9c204"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "node_inbound_policies",
        sa.Column("usage_coefficient_override", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    # Preserve the intent of existing non-neutral per-Inbound coefficients.
    op.execute(
        "UPDATE node_inbound_policies SET usage_coefficient_override = TRUE "
        "WHERE usage_coefficient <> 1.0"
    )


def downgrade():
    op.drop_column("node_inbound_policies", "usage_coefficient_override")
