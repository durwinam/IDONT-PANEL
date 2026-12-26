"""Encrypt stored Node API keys, proxy credentials, and WARP profiles.

Revision ID: e63a0f4c9d21
Revises: 7c4a1e9d2b60
"""

from alembic import op
import sqlalchemy as sa

from app.db.secure_types import (
    _get_fernet,
    decrypt_secret_json,
    decrypt_secret_string,
    encrypt_secret_json,
    encrypt_secret_string,
    is_encrypted_secret_json,
    is_encrypted_secret_string,
)

revision = "e63a0f4c9d21"
down_revision = "7c4a1e9d2b60"
branch_labels = None
depends_on = None


def _node_rows(bind):
    return bind.execute(sa.text("SELECT id, api_key, proxy_url FROM nodes")).mappings().all()


def _warp_table():
    return sa.table(
        "node_warp_profiles",
        sa.column("id", sa.Integer),
        sa.column("outbound_config", sa.JSON),
    )


def upgrade() -> None:
    from config import runtime_settings
    if runtime_settings.testing:
        return
    fernet = _get_fernet()
    if fernet is None:
        raise RuntimeError(
            "PASARGUARD_ENCRYPTION_KEY is required before upgrading: the installer must create/preserve it"
        )

    bind = op.get_bind()
    # Expand both bounded string columns before writing Fernet ciphertext.
    with op.batch_alter_table("nodes") as batch_op:
        batch_op.alter_column(
            "api_key", existing_type=sa.String(length=36), type_=sa.String(length=256), existing_nullable=True
        )
        batch_op.alter_column(
            "proxy_url", existing_type=sa.String(length=256), type_=sa.String(length=768), existing_nullable=True
        )

    for row in _node_rows(bind):
        api_key = row["api_key"]
        if api_key and not is_encrypted_secret_string(api_key, fernet):
            bind.execute(
                sa.text("UPDATE nodes SET api_key = :value WHERE id = :id"),
                {"id": row["id"], "value": encrypt_secret_string(api_key, fernet)},
            )
        proxy_url = row["proxy_url"]
        if proxy_url is not None and not is_encrypted_secret_string(proxy_url, fernet):
            bind.execute(
                sa.text("UPDATE nodes SET proxy_url = :value WHERE id = :id"),
                {"id": row["id"], "value": encrypt_secret_string(proxy_url, fernet)},
            )

    warp_table = _warp_table()
    warp_rows = bind.execute(sa.select(warp_table.c.id, warp_table.c.outbound_config)).mappings().all()
    for row in warp_rows:
        value = row["outbound_config"]
        if isinstance(value, str):
            import json
            value = json.loads(value)
        if isinstance(value, dict) and not is_encrypted_secret_json(value, fernet):
            bind.execute(
                warp_table.update().where(warp_table.c.id == row["id"]).values(
                    outbound_config=encrypt_secret_json(value, fernet)
                )
            )


def downgrade() -> None:
    fernet = _get_fernet()
    if fernet is None:
        raise RuntimeError("PASARGUARD_ENCRYPTION_KEY is required to decrypt stored Node credentials")
    bind = op.get_bind()

    for row in _node_rows(bind):
        api_key = row["api_key"]
        if api_key and is_encrypted_secret_string(api_key, fernet):
            bind.execute(
                sa.text("UPDATE nodes SET api_key = :value WHERE id = :id"),
                {"id": row["id"], "value": decrypt_secret_string(api_key, fernet)},
            )
        proxy_url = row["proxy_url"]
        if proxy_url and is_encrypted_secret_string(proxy_url, fernet):
            bind.execute(
                sa.text("UPDATE nodes SET proxy_url = :value WHERE id = :id"),
                {"id": row["id"], "value": decrypt_secret_string(proxy_url, fernet)},
            )

    warp_table = _warp_table()
    warp_rows = bind.execute(sa.select(warp_table.c.id, warp_table.c.outbound_config)).mappings().all()
    for row in warp_rows:
        value = row["outbound_config"]
        if isinstance(value, str):
            import json
            value = json.loads(value)
        if isinstance(value, dict) and is_encrypted_secret_json(value, fernet):
            bind.execute(
                warp_table.update().where(warp_table.c.id == row["id"]).values(
                    outbound_config=decrypt_secret_json(value, fernet)
                )
            )

    with op.batch_alter_table("nodes") as batch_op:
        batch_op.alter_column(
            "api_key", existing_type=sa.String(length=256), type_=sa.String(length=36), existing_nullable=True
        )
        batch_op.alter_column(
            "proxy_url", existing_type=sa.String(length=768), type_=sa.String(length=256), existing_nullable=True
        )
