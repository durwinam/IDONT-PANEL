"""Align external-resource uniqueness and MTProto proxy IDs with current models.

Revision ID: f7a2c9d4e610
Revises: e2b7a4c19d83
"""

import sqlalchemy as sa
from alembic import op

revision = "f7a2c9d4e610"
down_revision = "e2b7a4c19d83"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Current model stores encrypted URL values and enforces uniqueness on
    # (user_id, url). Remove the obsolete digest column/constraint introduced
    # by d1a8b7c6e5f4 so Alembic's schema check matches the model again.
    with op.batch_alter_table("user_external_resources", recreate="auto") as batch:
        batch.drop_constraint(
            "uq_user_external_resource_url_hash",
            type_="unique",
        )
        batch.drop_column("url_hash")
        batch.create_unique_constraint(
            "uq_user_external_resource_url",
            ["user_id", "url"],
        )

    # The current User model requires a non-null JSON list. Normalize legacy
    # NULL rows before restoring NOT NULL, compatible with SQLite/MySQL/Postgres.
    op.execute("UPDATE users SET mtproto_proxy_ids = '[]' WHERE mtproto_proxy_ids IS NULL")
    with op.batch_alter_table("users", recreate="auto") as batch:
        batch.alter_column(
            "mtproto_proxy_ids",
            existing_type=sa.JSON(),
            nullable=False,
        )


def downgrade() -> None:
    # Restore the nullable state from c9f5a2e37b47.
    with op.batch_alter_table("users", recreate="auto") as batch:
        batch.alter_column(
            "mtproto_proxy_ids",
            existing_type=sa.JSON(),
            nullable=True,
        )

    # Recreate the prior hashed uniqueness scheme. Keep url_hash nullable on
    # downgrade because safely backfilling hashes requires application crypto.
    with op.batch_alter_table("user_external_resources", recreate="auto") as batch:
        batch.drop_constraint(
            "uq_user_external_resource_url",
            type_="unique",
        )
        batch.add_column(sa.Column("url_hash", sa.String(length=64), nullable=True))
        batch.create_unique_constraint(
            "uq_user_external_resource_url_hash",
            ["user_id", "url_hash"],
        )
