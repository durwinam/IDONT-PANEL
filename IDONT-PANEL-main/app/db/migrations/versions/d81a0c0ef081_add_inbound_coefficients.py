"""add inbound coefficients"""

import sqlalchemy as sa
from alembic import op

revision = "d81a0c0ef081"
down_revision = "c18a7d2f9b41"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inbound_coefficients",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("inbound_tag", sa.String(256), nullable=False, unique=True),
        sa.Column("usage_coefficient", sa.Float(), nullable=False, server_default="1.0"),
    )


def downgrade() -> None:
    op.drop_table("inbound_coefficients")
