from types import SimpleNamespace
from uuid import UUID


from app.models.host import CreateHost
from app.models.subscription import SubscriptionInboundData, TCPTransportConfig, TLSConfig
from app.subscription.links import StandardLinks
from app.subscription.share import apply_admin_host_visibility


class HostStub:
    def __init__(self, host_id, remark="Original", priority=0):
        self.id = host_id
        self.remark = remark
        self.priority = priority

    def model_copy(self, update=None):
        update = update or {}
        return HostStub(
            self.id,
            update.get("remark", self.remark),
            update.get("priority", self.priority),
        )


def test_owner_sees_new_hosts_without_preference_rows():
    hosts = [HostStub(1), HostStub(2)]
    visible = apply_admin_host_visibility(hosts, {}, is_owner=True)
    assert [host.id for host in visible] == [1, 2]


def test_non_owner_hosts_default_visible_but_explicit_owner_unassignment_and_personal_hide_are_enforced():
    hosts = [HostStub(1), HostStub(2), HostStub(3), HostStub(4)]
    prefs = {
        1: SimpleNamespace(is_assigned=True, is_enabled=True, custom_remark="Assigned", custom_priority=2),
        2: SimpleNamespace(is_assigned=False, is_enabled=True, custom_remark=None, custom_priority=None),
        3: SimpleNamespace(is_assigned=True, is_enabled=False, custom_remark=None, custom_priority=None),
    }
    visible = apply_admin_host_visibility(hosts, prefs, is_owner=False)
    assert [host.id for host in visible] == [4, 1]  # ordered by priority
    assert visible[1].remark == "Assigned"


def test_owner_can_hide_host_but_unassigned_new_host_remains_visible():
    hosts = [HostStub(1), HostStub(2)]
    prefs = {1: SimpleNamespace(is_assigned=False, is_enabled=False, custom_remark=None, custom_priority=None)}
    visible = apply_admin_host_visibility(hosts, prefs, is_owner=True)
    assert [host.id for host in visible] == [2]


def test_ip_only_host_is_valid_without_host_or_sni_domain():
    host = CreateHost(remark="Direct IP", address={"203.0.113.10"}, inbound_tag="vless-in", priority=0)
    assert host.address == {"203.0.113.10"}
    assert host.host == set()
    assert host.sni == set()


def test_host_model_preserves_original_pasarguard_optional_address_contract():
    # The original Host model permits an empty address set; endpoint resolution
    # follows the upstream Host/core behavior rather than a Pro-only validator.
    host = CreateHost(remark="Default endpoint", address=set(), inbound_tag="vless-in", priority=0)
    assert host.address == set()


def test_vless_link_uses_ip_and_port_without_host_or_sni():
    inbound = SubscriptionInboundData(
        remark="Direct IP",
        inbound_tag="vless-in",
        protocol="vless",
        address=["203.0.113.10"],
        port=443,
        network="tcp",
        tls_config=TLSConfig(),
        transport_config=TCPTransportConfig(),
    )
    links = StandardLinks()
    links.add("Direct IP", "203.0.113.10", inbound, {"id": str(UUID("12345678-1234-5678-1234-567812345678"))})
    result = links.render()
    assert result.startswith("vless://12345678-1234-5678-1234-567812345678@203.0.113.10:443?")
    assert "#Direct%20IP" in result
    assert "sni=" not in result
    assert "host=" not in result


def test_subscription_inbound_data_preserves_host_id_for_personal_preferences():
    inbound = SubscriptionInboundData(
        id=42,
        remark="Host 42",
        inbound_tag="vless-in",
        protocol="vless",
        address=["203.0.113.42"],
        port=443,
        network="tcp",
        tls_config=TLSConfig(),
        transport_config=TCPTransportConfig(),
    )
    restored = SubscriptionInboundData.model_validate(inbound.model_dump())
    assert restored.id == 42


def test_personal_host_preferences_keep_explicit_order():
    hosts = [HostStub(1, priority=0), HostStub(2, priority=1)]
    prefs = {
        1: SimpleNamespace(is_assigned=True, is_enabled=True, custom_remark=None, custom_priority=20),
        2: SimpleNamespace(is_assigned=True, is_enabled=True, custom_remark=None, custom_priority=10),
    }
    visible = apply_admin_host_visibility(hosts, prefs, is_owner=False)
    assert [host.id for host in visible] == [2, 1]
