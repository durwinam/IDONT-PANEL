"""Use a compact SHA-256 index for external-resource URL uniqueness.

Revision ID: d1a8b7c6e5f4
Revises: c9f5a2e37b47
"""

import hashlib

import sqlalchemy as sa
from alembic import op

revision = "d1a8b7c6e5f4"
down_revision = "c9f5a2e37b47"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "user_external_resources",
        sa.Column("url_hash", sa.String(length=64), nullable=True),
    )

    # URLs may be stored as plaintext in older installations or encrypted by
    # EncryptedString in newer ones. Hash the original URL value after decrypting
    # so new writes and existing records use the same stable digest.
    from app.db.secure_types import decrypt_secret_string

    connection = op.get_bind()
    rows = connection.execute(
        sa.text("SELECT id, url FROM user_external_resources")
    ).fetchall()
    for row_id, stored_url in rows:
        plain_url = decrypt_secret_string(stored_url)
        digest = hashlib.sha256(plain_url.encode("utf-8")).hexdigest()
        connection.execute(
            sa.text("UPDATE user_external_resources SET url_hash = :digest WHERE id = :id"),
            {"digest": digest, "id": row_id},
        )

    # MySQL/MariaDB intentionally skipped this oversized URL constraint in
    # an earlier migration. Drop it only when the current database has it.
    inspector = sa.inspect(connection)
    existing_unique_names = {
        item["name"] for item in inspector.get_unique_constraints("user_external_resources")
    }
    if "uq_user_external_resource_url" in existing_unique_names:
        op.drop_constraint(
            "uq_user_external_resource_url",
            "user_external_resources",
            type_="unique",
        )
    op.alter_column(
        "user_external_resources",
        "url_hash",
        existing_type=sa.String(length=64),
        nullable=False,
    )
    op.create_unique_constraint(
        "uq_user_external_resource_url_hash",
        "user_external_resources",
        ["user_id", "url_hash"],
    )


def downgrade() -> None:
    op.drop_constraint(
        "uq_user_external_resource_url_hash",
        "user_external_resources",
        type_="unique",
    )
    op.drop_column("user_external_resources", "url_hash")
    op.create_unique_constraint(
        "uq_user_external_resource_url",
        "user_external_resources",
        ["user_id", "url"],
    )
