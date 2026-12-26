import base64
import binascii
import ipaddress
import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


_WIREGUARD_KEY_RE = re.compile(r"^[A-Za-z0-9+/]{43}=$")
_DOMAIN_RE = re.compile(
    r"^(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*"
    r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$"
)


def _validate_wireguard_key(value: Any, label: str) -> None:
    if not isinstance(value, str) or not _WIREGUARD_KEY_RE.fullmatch(value):
        raise ValueError(f"WireGuard {label} must be a base64-encoded 32-byte key")
    try:
        decoded = base64.b64decode(value, validate=True)
    except (binascii.Error, ValueError):
        raise ValueError(f"WireGuard {label} must be valid base64") from None
    if len(decoded) != 32:
        raise ValueError(f"WireGuard {label} must decode to exactly 32 bytes")


def _validate_wireguard_endpoint(value: Any) -> None:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Each WireGuard peer requires an endpoint")
    endpoint = value.strip()
    host = ""
    port_text = ""
    if endpoint.startswith("["):
        closing = endpoint.find("]")
        if closing < 0 or endpoint[closing + 1:closing + 2] != ":":
            raise ValueError("WireGuard endpoint must be host:port or [IPv6]:port")
        host, port_text = endpoint[1:closing], endpoint[closing + 2:]
        try:
            ipaddress.IPv6Address(host)
        except ValueError:
            raise ValueError("Bracketed WireGuard endpoint host must be IPv6") from None
    else:
        if endpoint.count(":") != 1:
            raise ValueError("WireGuard endpoint must be host:port or [IPv6]:port")
        host, port_text = endpoint.rsplit(":", 1)
        try:
            ipaddress.ip_address(host)
        except ValueError:
            if not _DOMAIN_RE.fullmatch(host):
                raise ValueError("WireGuard endpoint host must be a valid IP address or domain") from None
    if not port_text.isdigit() or not 1 <= int(port_text) <= 65535:
        raise ValueError("WireGuard endpoint port must be between 1 and 65535")


class WarpProfileCreate(BaseModel):
    tag: str = Field(min_length=2, max_length=128, pattern=r"^[A-Za-z0-9_.-]+$")
    inbound_tags: list[str] = Field(min_length=1, max_length=256)
    outbound_config: dict[str, Any]
    enabled: bool = True

    @field_validator("inbound_tags")
    @classmethod
    def validate_inbound_tags(cls, values):
        cleaned = [value.strip() for value in values if isinstance(value, str) and value.strip()]
        if len(cleaned) != len(values) or len(cleaned) != len(set(cleaned)):
            raise ValueError("Inbound tags must be non-empty and unique")
        return cleaned

    @model_validator(mode="after")
    def validate_wireguard_outbound(self):
        outbound = self.outbound_config
        if outbound.get("protocol") != "wireguard":
            raise ValueError("WARP profiles must use an Xray WireGuard outbound")
        if outbound.get("tag") not in (None, self.tag):
            raise ValueError("Outbound tag must match the profile tag")
        settings = outbound.get("settings")
        if not isinstance(settings, dict) or not isinstance(settings.get("secretKey"), str):
            raise ValueError("WireGuard outbound settings.secretKey is required")
        _validate_wireguard_key(settings["secretKey"], "secretKey")
        peers = settings.get("peers")
        if not isinstance(peers, list) or not peers:
            raise ValueError("At least one WireGuard peer is required")
        for peer in peers:
            if not isinstance(peer, dict):
                raise ValueError("Each WireGuard peer must be an object")
            _validate_wireguard_key(peer.get("publicKey"), "peer publicKey")
            _validate_wireguard_endpoint(peer.get("endpoint"))
            allowed = peer.get("allowedIPs")
            if not isinstance(allowed, list) or not allowed:
                raise ValueError("Each WireGuard peer requires allowedIPs")
            for network in allowed:
                if not isinstance(network, str):
                    raise ValueError("WireGuard allowedIPs entries must be strings")
                try:
                    ipaddress.ip_network(network, strict=False)
                except ValueError:
                    raise ValueError(f"Invalid WireGuard allowed IP/CIDR: {network}") from None
        outbound["tag"] = self.tag
        return self


class WarpProfileUpdate(BaseModel):
    inbound_tags: list[str] | None = Field(default=None, min_length=1, max_length=256)
    outbound_config: dict[str, Any] | None = None
    enabled: bool | None = None

    @field_validator("inbound_tags")
    @classmethod
    def validate_inbound_tags(cls, values):
        if values is None:
            return values
        cleaned = [value.strip() for value in values if isinstance(value, str) and value.strip()]
        if len(cleaned) != len(values) or len(cleaned) != len(set(cleaned)):
            raise ValueError("Inbound tags must be non-empty and unique")
        return cleaned


class WarpProfileView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    node_id: int
    tag: str
    inbound_tags: list[str]
    enabled: bool
    updated_at: Any
    has_private_key: bool = True
