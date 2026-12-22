"""Remove the deprecated Host-level traffic multiplier.

Revision ID: f4a8c2d91e70
Revises: e92b1d4f7a30, 0f8a6c2d9e41
"""
from alembic import op
import sqlalchemy as sa

revision = "f4a8c2d91e70"
down_revision = ("e92b1d4f7a30", "0f8a6c2d9e41")
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "hosts" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("hosts")}
        if "multiplier" in columns:
            with op.batch_alter_table("hosts") as batch_op:
                batch_op.drop_column("multiplier")


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "hosts" in inspector.get_table_names():
        columns = {column["name"] for column in inspector.get_columns("hosts")}
        if "multiplier" not in columns:
            with op.batch_alter_table("hosts") as batch_op:
                batch_op.add_column(sa.Column("multiplier", sa.Float(), nullable=False, server_default="1.0"))
