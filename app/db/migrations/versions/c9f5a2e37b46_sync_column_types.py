"""sync column types with models

Revision ID: c9f5a2e37b46
Revises: b8e4d1f26a35
"""

import sqlalchemy as sa
from alembic import op

revision = "c9f5a2e37b46"
down_revision = "b8e4d1f26a35"
branch_labels = None
depends_on = None

COLUMNS = (
    ("admin_mtproto_proxies", "data_limit", sa.Integer(), sa.BigInteger()),
    ("admins", "created_by_admin_id", sa.Integer(), sa.BigInteger()),
    ("nodes", "api_key", sa.String(36), sa.String(256)),
    ("nodes", "proxy_url", sa.String(256), sa.String(768)),
)


def _alter(table, column, old, new):
    info = next(c for c in sa.inspect(op.get_bind()).get_columns(table) if c["name"] == column)
    with op.batch_alter_table(table) as batch:
        batch.alter_column(column, existing_type=old, type_=new, existing_nullable=info["nullable"])


def _alter_ids(old, new):
    # SQLite keeps INTEGER primary keys (required for autoincrement)
    if op.get_bind().dialect.name == "sqlite":
        return
    for table in ("inbound_coefficients", "mtproto_tunnels"):
        op.alter_column(table, "id", existing_type=old, type_=new, existing_nullable=False, autoincrement=True)


def upgrade() -> None:
    if op.get_bind().dialect.name in ("mysql", "mariadb"):
        # Expression default: required by MySQL 8 for JSON columns
        op.execute("ALTER TABLE users ALTER COLUMN mtproto_proxy_ids SET DEFAULT ('[]')")
    _alter_ids(sa.Integer(), sa.BigInteger())
    # The column was added without its default on MySQL/MariaDB (expression default for JSON).
    if op.get_bind().dialect.name in ("mysql", "mariadb"):
        op.alter_column(
            "users",
            "mtproto_proxy_ids",
            existing_type=sa.JSON(),
            existing_nullable=False,
            server_default=sa.text("('[]')"),
        )
    for table, column, old, new in COLUMNS:
        _alter(table, column, old, new)


def downgrade() -> None:
    _alter_ids(sa.BigInteger(), sa.Integer())
    for table, column, old, new in COLUMNS:
        _alter(table, column, new, old)
