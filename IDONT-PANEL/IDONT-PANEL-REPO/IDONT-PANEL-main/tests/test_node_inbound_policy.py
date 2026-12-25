from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.db.models import AdminHostPreference, NodeInboundPolicy
from app.models.node_inbound import NodeInboundPolicyUpdate
from app.models.personal_host import PersonalHostPreferenceList
from app.operation.node import _filter_disabled_inbounds
import json


def _load_migration(name: str):
    migration_path = Path(__file__).parents[1] / "app/db/migrations/versions" / name
    spec = spec_from_file_location(name.removesuffix(".py"), migration_path)
    assert spec and spec.loader
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_personal_host_preferences_are_admin_scoped_and_display_only():
    assert AdminHostPreference.__tablename__ == "admin_host_preferences"
    unique = {
        tuple(column.name for column in constraint.columns)
        for constraint in AdminHostPreference.__table__.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }
    assert ("admin_id", "host_id") in unique
    assert "custom_remark" in AdminHostPreference.__table__.columns
    assert "custom_priority" in AdminHostPreference.__table__.columns
    assert "address" not in AdminHostPreference.__table__.columns
    assert "port" not in AdminHostPreference.__table__.columns


def test_personal_host_schema_rejects_duplicate_host_ids():
    with pytest.raises(ValidationError):
        PersonalHostPreferenceList(items=[{"host_id": 1}, {"host_id": 1}])


def test_node_inbound_policy_schema_rejects_duplicate_tags_and_zero_quota():
    with pytest.raises(ValidationError):
        NodeInboundPolicyUpdate(items=[{"inbound_tag": "proxy"}, {"inbound_tag": "proxy"}])
    with pytest.raises(ValidationError):
        NodeInboundPolicyUpdate(items=[{"inbound_tag": "proxy", "quota_bytes": 0}])


def test_node_inbound_policy_table_has_node_tag_unique_key_and_actual_usage():
    assert NodeInboundPolicy.__tablename__ == "node_inbound_policies"
    unique = {
        tuple(column.name for column in constraint.columns)
        for constraint in NodeInboundPolicy.__table__.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }
    assert ("node_id", "inbound_tag") in unique
    assert {"quota_bytes", "usage_coefficient", "usage_coefficient_override", "used_bytes", "quota_reached", "sync_pending"}.issubset(
        NodeInboundPolicy.__table__.columns.keys()
    )


def test_new_migrations_are_chained_in_order():
    personal = _load_migration("4e7c2a9d1f63_admin_personal_host_preferences.py")
    inbound = _load_migration("5b1d8f3a6c20_node_inbound_policies.py")
    warp = _load_migration("6a2c9f1e8b40_node_warp_profiles.py")
    coefficient = _load_migration("7c4a1e9d2b60_add_node_inbound_usage_coefficient.py")
    coefficient_override = _load_migration("e7c4a91d2b60_inbound_coefficient_override.py")
    assert personal.down_revision == "3d9f6b2a1c80"
    assert inbound.down_revision == personal.revision
    assert warp.down_revision == inbound.revision
    assert coefficient.down_revision == warp.revision
    assert coefficient_override.down_revision == "d6f6a1b9c204"


def test_node_runtime_filter_removes_only_disabled_inbounds_from_a_copy():
    original = {
        "inbounds": [{"tag": "public-a"}, {"tag": "public-b"}, {"tag": "internal-api"}],
        "outbounds": [{"tag": "direct", "protocol": "freedom"}],
    }
    filtered = json.loads(_filter_disabled_inbounds(json.dumps(original), {"public-a"}))
    assert [item["tag"] for item in filtered["inbounds"]] == ["public-b", "internal-api"]
    assert original["inbounds"][0]["tag"] == "public-a"
    assert filtered["outbounds"] == original["outbounds"]


def test_node_runtime_filter_rejects_malformed_config():
    with pytest.raises(ValueError):
        _filter_disabled_inbounds('{"outbounds": []}', {"public-a"})


def test_node_inbound_usage_coefficient_validation_and_default():
    default = NodeInboundPolicyUpdate(items=[{"inbound_tag": "proxy"}])
    assert default.items[0].usage_coefficient == 1.0
    zero = NodeInboundPolicyUpdate(items=[{"inbound_tag": "proxy", "usage_coefficient": 0}])
    assert zero.items[0].usage_coefficient == 0
    assert zero.items[0].usage_coefficient_override is None
    explicit_one = NodeInboundPolicyUpdate(items=[{"inbound_tag": "proxy", "usage_coefficient": 1, "usage_coefficient_override": True}])
    assert explicit_one.items[0].usage_coefficient_override is True
    with pytest.raises(ValidationError):
        NodeInboundPolicyUpdate(items=[{"inbound_tag": "proxy", "usage_coefficient": 1001}])


def test_inbound_quota_is_based_on_real_bytes_not_billing_coefficient():
    from app.jobs.record_usages import _calculate_inbound_quota_state

    # A 2x billing coefficient must not consume twice the real inbound quota.
    used, reached, transition = _calculate_inbound_quota_state(
        used_bytes=900, raw_delta_bytes=100, quota_bytes=1_000, already_reached=False
    )
    assert used == 1_000
    assert reached is True
    assert transition is True


def test_inbound_quota_state_keeps_real_bytes_and_does_not_repeat_transition():
    from app.jobs.record_usages import _calculate_inbound_quota_state

    used, reached, transition = _calculate_inbound_quota_state(
        used_bytes=1_000, raw_delta_bytes=500, quota_bytes=1_000, already_reached=True
    )
    assert used == 1_500
    assert reached is True
    assert transition is False


def test_inbound_quota_without_limit_remains_unlimited():
    from app.jobs.record_usages import _calculate_inbound_quota_state

    used, reached, transition = _calculate_inbound_quota_state(
        used_bytes=100, raw_delta_bytes=50, quota_bytes=None, already_reached=False
    )
    assert used == 150
    assert reached is False
    assert transition is False


def test_subscription_url_prefix_uses_active_listener_port():
    from app.network_listener import apply_subscription_port

    assert apply_subscription_port("https://sub.example.com/base", 2096) == "https://sub.example.com:2096/base"
    assert apply_subscription_port("https://[2001:db8::1]/base", 2096) == "https://[2001:db8::1]:2096/base"
    assert apply_subscription_port("relative/path", 2096) == "relative/path"
