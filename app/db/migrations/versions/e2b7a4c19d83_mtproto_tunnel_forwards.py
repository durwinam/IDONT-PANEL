"""Store the port forwards published by an Iran tunnel link.

Revision ID: e2b7a4c19d83
Revises: d1a8b7c6e5f4
"""
from alembic import op
import sqlalchemy as sa

revision = "e2b7a4c19d83"
down_revision = "d1a8b7c6e5f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("mtproto_tunnels", sa.Column("forwards", sa.String(length=1024), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("mtproto_tunnels") as batch:
        batch.drop_column("forwards")
