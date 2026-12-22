"""add panel-wide inbound data limit"""

import sqlalchemy as sa
from alembic import op

revision = "e92b1d4f7a30"
down_revision = "d81a0c0ef081"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("inbound_coefficients", sa.Column("data_limit", sa.BigInteger(), nullable=False, server_default="0"))
    op.add_column("inbound_coefficients", sa.Column("used_bytes", sa.BigInteger(), nullable=False, server_default="0"))
    op.add_column("inbound_coefficients", sa.Column("limit_reached", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("inbound_coefficients", sa.Column("sync_pending", sa.Boolean(), nullable=False, server_default=sa.false()))


def downgrade() -> None:
    for name in ("sync_pending", "limit_reached", "used_bytes", "data_limit"):
        op.drop_column("inbound_coefficients", name)
