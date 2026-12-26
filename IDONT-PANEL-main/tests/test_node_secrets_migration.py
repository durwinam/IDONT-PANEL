import json
import importlib.util
from pathlib import Path

from alembic.migration import MigrationContext
from alembic.operations import Operations
from cryptography.fernet import Fernet
from sqlalchemy import create_engine, text

from app.db.secure_types import decrypt_secret_json, decrypt_secret_string
from config import runtime_settings


MIGRATION_PATH = (
    Path(__file__).parent
    / ".."
    / "app"
    / "db"
    / "migrations"
    / "versions"
    / "e63a0f4c9d21_encrypt_node_credentials.py"
).resolve()


def _load_migration():
    spec = importlib.util.spec_from_file_location("encrypt_node_credentials_migration", MIGRATION_PATH)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_upgrade_encrypts_and_downgrade_restores_node_secrets(monkeypatch):
    monkeypatch.setattr(runtime_settings, "testing", False)
    monkeypatch.setattr(runtime_settings, "encryption_key", Fernet.generate_key().decode())
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    node_api_key = "123e4567-e89b-12d3-a456-426614174000"
    proxy_url = "socks5://user:password@127.0.0.1:1080"
    warp_config = {"protocol": "wireguard", "settings": {"secretKey": "private-value"}}

    with engine.begin() as connection:
        connection.execute(
            text("CREATE TABLE nodes (id INTEGER PRIMARY KEY, api_key VARCHAR(36), proxy_url VARCHAR(256))")
        )
        connection.execute(text("CREATE TABLE node_warp_profiles (id INTEGER PRIMARY KEY, outbound_config JSON)"))
        connection.execute(
            text("INSERT INTO nodes (id, api_key, proxy_url) VALUES (1, :api_key, :proxy_url)"),
            {"api_key": node_api_key, "proxy_url": proxy_url},
        )
        connection.execute(
            text("INSERT INTO node_warp_profiles (id, outbound_config) VALUES (1, :config)"),
            {"config": json.dumps(warp_config)},
        )

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        stored_api_key, stored_proxy = connection.execute(
            text("SELECT api_key, proxy_url FROM nodes WHERE id = 1")
        ).one()
        stored_warp = json.loads(
            connection.execute(text("SELECT outbound_config FROM node_warp_profiles WHERE id = 1")).scalar_one()
        )
        assert stored_api_key.startswith("pgpenc:v1:")
        assert stored_proxy.startswith("pgpenc:v1:")
        assert stored_warp["__pasarguardpro_encrypted_v1__"].startswith("pgpenc:v1:")
        assert decrypt_secret_string(stored_api_key) == node_api_key
        assert decrypt_secret_string(stored_proxy) == proxy_url
        assert decrypt_secret_json(stored_warp) == warp_config

        with Operations.context(context):
            migration.downgrade()

        restored_api_key, restored_proxy = connection.execute(
            text("SELECT api_key, proxy_url FROM nodes WHERE id = 1")
        ).one()
        restored_warp = json.loads(
            connection.execute(text("SELECT outbound_config FROM node_warp_profiles WHERE id = 1")).scalar_one()
        )
        assert restored_api_key == node_api_key
        assert restored_proxy == proxy_url
        assert restored_warp == warp_config
