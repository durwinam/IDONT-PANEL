"""Add sponsor channel ad tag to admin MTProto proxies.

Revision ID: a7d3c9e15b24
Revises: f4a8c2d91e70
"""
from alembic import op
import sqlalchemy as sa

revision = "a7d3c9e15b24"
down_revision = "f4a8c2d91e70"
branch_labels = None
depends_on = None

TABLE = "admin_mtproto_proxies"


def _columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if TABLE not in inspector.get_table_names():
        return set()
    return {column["name"] for column in inspector.get_columns(TABLE)}


def upgrade() -> None:
    columns = _columns()
    if columns and "ad_tag" not in columns:
        with op.batch_alter_table(TABLE) as batch_op:
            batch_op.add_column(sa.Column("ad_tag", sa.String(length=32), nullable=True))


def downgrade() -> None:
    if "ad_tag" in _columns():
        with op.batch_alter_table(TABLE) as batch_op:
            batch_op.drop_column("ad_tag")
