"""add portable server default for users.mtproto_proxy_ids

Revision ID: c9f5a2e37b47
Revises: c9f5a2e37b46
"""

from alembic import op

revision = "c9f5a2e37b47"
down_revision = "c9f5a2e37b46"
branch_labels = None
depends_on = None


def upgrade() -> None:
    dialect = op.get_bind().dialect.name

    if dialect == "mysql":
        # MySQL requires expression syntax for JSON defaults.
        op.execute(
            "ALTER TABLE users ALTER COLUMN mtproto_proxy_ids SET DEFAULT (JSON_ARRAY())"
        )
    elif dialect == "mariadb":
        # MariaDB's JSON type is LONGTEXT-backed and accepts a literal default.
        op.execute(
            "ALTER TABLE users ALTER COLUMN mtproto_proxy_ids SET DEFAULT '[]'"
        )
    elif dialect == "postgresql":
        op.execute(
            "ALTER TABLE users ALTER COLUMN mtproto_proxy_ids SET DEFAULT '[]'::json"
        )
    # SQLite's schema already carries the default from the model when created;
    # altering a column default requires a table rebuild, so leave it unchanged.


def downgrade() -> None:
    dialect = op.get_bind().dialect.name
    if dialect in ("mysql", "mariadb", "postgresql"):
        op.execute(
            "ALTER TABLE users ALTER COLUMN mtproto_proxy_ids DROP DEFAULT"
        )
