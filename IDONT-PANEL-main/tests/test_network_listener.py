from app.network_listener import (
    active_subscription_port,
    apply_subscription_port,
    get_request_base_url,
    request_base_url_from_scope,
    reset_request_base_url,
    save_subscription_listener,
    set_request_base_url,
    load_subscription_listener,
)


def test_request_origin_is_used_for_ip_or_domain_without_global_prefix():
    scope = {
        "type": "http",
        "scheme": "https",
        "headers": [(b"host", b"panel.example.test:8443")],
        "server": ("0.0.0.0", 8000),
    }
    assert request_base_url_from_scope(scope) == "https://panel.example.test:8443"
    assert apply_subscription_port(request_base_url_from_scope(scope), 2096, replace_existing=True) == "https://panel.example.test:2096"


def test_request_origin_supports_ipv6_host_header():
    scope = {
        "type": "http",
        "scheme": "https",
        "headers": [(b"host", b"[2001:db8::10]:8443")],
        "server": ("::", 8000),
    }
    assert request_base_url_from_scope(scope) == "https://[2001:db8::10]:8443"
    assert apply_subscription_port(request_base_url_from_scope(scope), 2096, replace_existing=True) == "https://[2001:db8::10]:2096"


def test_request_origin_rejects_malformed_authority():
    scope = {"type": "http", "scheme": "https", "headers": [(b"host", b"bad host:99999")], "server": None}
    assert request_base_url_from_scope(scope) is None


def test_request_origin_context_is_scoped():
    token = set_request_base_url("https://panel.example.test")
    try:
        assert get_request_base_url() == "https://panel.example.test"
    finally:
        reset_request_base_url(token)
    assert get_request_base_url() is None


def test_listener_configuration_persists_the_selected_subscription_port(monkeypatch, tmp_path):
    config_file = tmp_path / "network-settings.json"
    monkeypatch.setenv("IDONTPANEL_NETWORK_CONFIG", str(config_file))
    save_subscription_listener(True, 2096)
    assert load_subscription_listener() == {"enabled": True, "port": 2096}
    save_subscription_listener(False, None)
    assert load_subscription_listener() == {"enabled": False, "port": None}


def test_active_port_is_the_runtime_listener_port(monkeypatch, tmp_path):
    monkeypatch.setenv("IDONTPANEL_NETWORK_CONFIG", str(tmp_path / "network-settings.json"))
    monkeypatch.setenv("IDONTPANEL_ACTIVE_SUBSCRIPTION_PORT", "2096")
    assert active_subscription_port() == 2096


def test_explicit_custom_subscription_port_is_preserved():
    assert apply_subscription_port("https://sub.example.test:9443/base", 2096) == "https://sub.example.test:9443/base"


def test_subscription_listener_port_is_added_when_url_has_no_port():
    assert apply_subscription_port("https://sub.example.test/base", 2096) == "https://sub.example.test:2096/base"


def test_request_origin_replaces_primary_port_with_subscription_port():
    assert apply_subscription_port(
        "https://panel.example.test:8443", 2096, replace_existing=True
    ) == "https://panel.example.test:2096"


def test_configured_custom_port_is_not_replaced_by_subscription_listener():
    assert apply_subscription_port(
        "https://admin.example.test:9443/base", 2096
    ) == "https://admin.example.test:9443/base"
