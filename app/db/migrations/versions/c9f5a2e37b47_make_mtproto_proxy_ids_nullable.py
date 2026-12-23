"""make MTProto proxy ids nullable for bulk inserts

Revision ID: c9f5a2e37b47
Revises: c9f5a2e37b46
"""

import sqlalchemy as sa
from alembic import op

revision = "c9f5a2e37b47"
down_revision = "c9f5a2e37b46"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "mtproto_proxy_ids",
            existing_type=sa.JSON(),
            nullable=True,
        )


def downgrade() -> None:
    # Normalize NULLs before restoring NOT NULL on databases that support it.
    op.execute("UPDATE users SET mtproto_proxy_ids = '[]' WHERE mtproto_proxy_ids IS NULL")
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "mtproto_proxy_ids",
            existing_type=sa.JSON(),
            nullable=False,
        )
