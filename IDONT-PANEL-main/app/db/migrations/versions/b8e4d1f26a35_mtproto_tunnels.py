"""MTProto tunnels table and per-proxy connection mode.

Revision ID: b8e4d1f26a35
Revises: a7d3c9e15b24
"""
from alembic import op
import sqlalchemy as sa

revision = "b8e4d1f26a35"
down_revision = "a7d3c9e15b24"
branch_labels = None
depends_on = None

PROXIES = "admin_mtproto_proxies"
NEW_COLUMNS = (
    ("tunnel_id", sa.Integer()), ("forward_name", sa.String(length=31)), ("forward_port", sa.Integer()),
    ("direct_host", sa.String(length=253)), ("direct_port", sa.Integer()),
)


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    tables = set(inspector.get_table_names())
    if "mtproto_tunnels" not in tables:
        op.create_table(
            "mtproto_tunnels",
            sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("name", sa.String(length=128), nullable=False, unique=True),
            sa.Column("host", sa.String(length=253), nullable=False),
            sa.Column("tunnel_port", sa.Integer(), nullable=False),
            sa.Column("token", sa.String(length=512), nullable=False),
            sa.Column("pubkey", sa.String(length=128), nullable=False),
        )
    if PROXIES in tables:
        existing = {c["name"] for c in inspector.get_columns(PROXIES)}
        with op.batch_alter_table(PROXIES) as batch_op:
            for name, kind in NEW_COLUMNS:
                if name not in existing:
                    batch_op.add_column(sa.Column(name, kind, nullable=True))


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if PROXIES in inspector.get_table_names():
        existing = {c["name"] for c in inspector.get_columns(PROXIES)}
        with op.batch_alter_table(PROXIES) as batch_op:
            for name, _ in NEW_COLUMNS:
                if name in existing:
                    batch_op.drop_column(name)
    if "mtproto_tunnels" in inspector.get_table_names():
        op.drop_table("mtproto_tunnels")
