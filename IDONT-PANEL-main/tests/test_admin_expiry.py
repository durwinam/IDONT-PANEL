from datetime import UTC, datetime, timedelta

from app.db.crud.admin import _configured_admin_validity_days, _remaining_admin_validity_days
from app.db.models import Admin


def test_admin_expiry_schema_has_separate_manual_and_expiry_state():
    columns = Admin.__table__.columns
    assert "validity_started_at" in columns
    assert "expires_at" in columns
    assert "expiry_disabled" in columns


def test_remaining_admin_validity_days_handles_unlimited_active_and_expired():
    now = datetime.now(UTC)
    assert _remaining_admin_validity_days(None) == 0
    assert _remaining_admin_validity_days(now + timedelta(days=14)) == 14
    assert _remaining_admin_validity_days(now - timedelta(seconds=1)) == 0
    assert _configured_admin_validity_days(now, now + timedelta(days=30)) == 30
    assert _configured_admin_validity_days(None, None) == 0


def test_expiry_migration_follows_inbound_usage_migration():
    from importlib.util import module_from_spec, spec_from_file_location
    from pathlib import Path

    migration_path = Path(__file__).parents[1] / "app/db/migrations/versions/3d9f6b2a1c80_admin_account_expiry.py"
    spec = spec_from_file_location("admin_expiry_migration", migration_path)
    assert spec and spec.loader
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    assert migration.revision == "3d9f6b2a1c80"
    assert migration.down_revision == "2c8e7a1d9b40"
