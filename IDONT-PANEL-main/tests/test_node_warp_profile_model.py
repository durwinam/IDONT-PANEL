"""Regression tests for the per-node WARP SQLAlchemy model."""

from app.db.models import NodeWarpProfile


def test_node_warp_profile_dataclass_defaults_are_ordered():
    profile = NodeWarpProfile(node_id=1, tag="warp-test")

    assert profile.inbound_tags == []
    assert profile.outbound_config == {}
    assert profile.enabled is True


def test_warp_profile_model_validates_wireguard_key_endpoint_and_cidrs():
    import pytest
    from app.models.warp import WarpProfileCreate

    key = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
    base = {
        "tag": "warp-de",
        "inbound_tags": ["vless-in"],
        "outbound_config": {
            "protocol": "wireguard",
            "settings": {
                "secretKey": key,
                "peers": [{"publicKey": key, "endpoint": "engage.cloudflareclient.com:2408", "allowedIPs": ["0.0.0.0/0", "::/0"]}],
            },
        },
    }
    assert WarpProfileCreate(**base).outbound_config["tag"] == "warp-de"

    bad_key = {**base, "outbound_config": {**base["outbound_config"], "settings": {**base["outbound_config"]["settings"], "secretKey": "not-a-key"}}}
    with pytest.raises(ValueError, match="base64"):
        WarpProfileCreate(**bad_key)

    bad_endpoint = {**base, "outbound_config": {**base["outbound_config"], "settings": {**base["outbound_config"]["settings"], "peers": [{"publicKey": key, "endpoint": "example.com:99999", "allowedIPs": ["0.0.0.0/0"]}]}}}
    with pytest.raises(ValueError, match="port"):
        WarpProfileCreate(**bad_endpoint)

    bad_cidr = {**base, "outbound_config": {**base["outbound_config"], "settings": {**base["outbound_config"]["settings"], "peers": [{"publicKey": key, "endpoint": "example.com:2408", "allowedIPs": ["not-a-cidr"]}]}}}
    with pytest.raises(ValueError, match="allowed IP/CIDR"):
        WarpProfileCreate(**bad_cidr)
