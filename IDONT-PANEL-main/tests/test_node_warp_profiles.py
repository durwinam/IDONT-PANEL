import json
from types import SimpleNamespace

import pytest

from app.operation.node import _apply_node_warp_profiles


def _profile(tag="warp-de", inbound_tags=None):
    return SimpleNamespace(
        tag=tag,
        inbound_tags=inbound_tags or ["vless-in"],
        outbound_config={
            "tag": tag,
            "protocol": "wireguard",
            "settings": {
                "secretKey": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
                "peers": [
                    {
                        "publicKey": "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
                        "endpoint": "engage.cloudflareclient.com:2408",
                        "allowedIPs": ["0.0.0.0/0", "::/0"],
                    }
                ],
            },
        },
    )


def test_warp_profiles_are_injected_only_into_runtime_copy():
    source = {
        "inbounds": [{"tag": "vless-in"}],
        "outbounds": [{"tag": "direct", "protocol": "freedom"}],
        "routing": {"rules": [{"type": "field", "outboundTag": "direct"}]},
    }
    original = json.dumps(source)
    runtime = json.loads(_apply_node_warp_profiles(original, [_profile()]))

    assert len(source["outbounds"]) == 1
    assert len(runtime["outbounds"]) == 2
    assert runtime["outbounds"][1]["tag"] == "warp-de"
    assert runtime["routing"]["rules"][0] == {
        "type": "field",
        "inboundTag": ["vless-in"],
        "outboundTag": "warp-de",
    }
    assert runtime["routing"]["rules"][1]["outboundTag"] == "direct"


def test_warp_profile_rejects_existing_outbound_tag_collision():
    source = {
        "inbounds": [{"tag": "vless-in"}],
        "outbounds": [{"tag": "warp-de", "protocol": "freedom"}],
    }
    with pytest.raises(ValueError, match="conflicts"):
        _apply_node_warp_profiles(json.dumps(source), [_profile()])


def test_no_profiles_preserves_exact_runtime_config():
    source = '{"inbounds":[],"outbounds":[]}'
    assert _apply_node_warp_profiles(source, []) == source


def test_warp_profiles_cannot_claim_the_same_inbound():
    source = {
        "inbounds": [{"tag": "vless-in"}],
        "outbounds": [{"tag": "direct", "protocol": "freedom"}],
        "routing": {"rules": []},
    }
    with pytest.raises(ValueError, match="share inbound tags"):
        _apply_node_warp_profiles(json.dumps(source), [_profile("warp-de"), _profile("warp-nl")])


def test_warp_profile_rejects_missing_inbound_tag():
    source = {"inbounds": [], "outbounds": [], "routing": {"rules": []}}
    with pytest.raises(ValueError, match="missing inbounds"):
        _apply_node_warp_profiles(json.dumps(source), [_profile()])


def test_multiple_warp_profiles_keep_independent_inbound_routes_and_identities():
    source = {
        "inbounds": [{"tag": "de-in"}, {"tag": "nl-in"}],
        "outbounds": [{"tag": "direct", "protocol": "freedom"}],
        "routing": {"rules": []},
    }
    de = _profile("warp-de", ["de-in"])
    nl = _profile("warp-nl", ["nl-in"])
    nl.outbound_config["settings"]["secretKey"] = "BBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBBB="
    runtime = json.loads(_apply_node_warp_profiles(json.dumps(source), [de, nl]))

    outbounds = {item["tag"]: item for item in runtime["outbounds"]}
    routes = {tuple(rule["inboundTag"]): rule["outboundTag"] for rule in runtime["routing"]["rules"] if "inboundTag" in rule}
    assert set(outbounds) == {"direct", "warp-de", "warp-nl"}
    assert outbounds["warp-de"]["settings"]["secretKey"] != outbounds["warp-nl"]["settings"]["secretKey"]
    assert routes == {("de-in",): "warp-de", ("nl-in",): "warp-nl"}
