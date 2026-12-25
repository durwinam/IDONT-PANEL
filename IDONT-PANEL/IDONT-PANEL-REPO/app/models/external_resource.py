from datetime import datetime
from pydantic import BaseModel, Field, field_validator
from urllib.parse import urlsplit
import ipaddress
import re

_ALLOWED_SHARE_SCHEMES = {"vless", "vmess", "trojan", "ss", "socks", "http", "https", "wireguard", "hysteria2", "tuic"}


def normalize_external_url(value: str) -> str:
    """Clean pasted links (iOS adds `mailto:` to uuid@host links; strip spaces/newlines/zero-width chars)."""
    value = "".join(ch for ch in (value or "") if ch not in "\u200b\u200c\u200d\ufeff\r\n\t").strip()
    value = re.sub(r"^(?P<scheme>[A-Za-z][A-Za-z0-9+.-]*)://mailto:", r"\g<scheme>://", value)
    return value


class ExternalResourceCreate(BaseModel):
    resource_type: str = "share_link"
    name: str = Field(default="", max_length=128)
    url: str = Field(min_length=8, max_length=4096)
    prefix: str = Field(default="", max_length=64)
    enabled: bool = True
    sort_order: int = Field(default=0, ge=0, le=100000)
    expires_at: datetime | None = None

    @field_validator("resource_type")
    @classmethod
    def validate_type(cls, value: str) -> str:
        if value not in {"share_link", "subscription"}:
            raise ValueError("resource_type must be share_link or subscription")
        return value

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str, info):
        value = normalize_external_url(value)
        kind = info.data.get("resource_type", "share_link")
        parsed = urlsplit(value)
        if parsed.scheme.lower() in {"http", "https"} and (parsed.username is not None or parsed.password is not None):
            raise ValueError("Credentials embedded in URLs are not allowed")
        if kind == "share_link":
            if parsed.scheme.lower() not in _ALLOWED_SHARE_SCHEMES:
                raise ValueError("Unsupported share-link protocol")
            if not parsed.netloc:
                raise ValueError("Share link must contain a valid destination")
        else:
            if parsed.scheme.lower() != "https" or not parsed.hostname:
                raise ValueError("External subscriptions must use HTTPS")
            host = parsed.hostname.lower().rstrip(".")
            if host in {"localhost", "localhost.localdomain", "metadata.google.internal"} or host.endswith(".localhost") or host.endswith(".local"):
                raise ValueError("Local and metadata hosts are not allowed")
            try:
                address = ipaddress.ip_address(host)
            except ValueError:
                address = None
            if address is not None and not address.is_global:
                raise ValueError("Private, loopback and reserved IP addresses are not allowed")
        return value


class ExternalResourceUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=128)
    url: str | None = Field(default=None, min_length=8, max_length=4096)
    prefix: str | None = Field(default=None, max_length=64)
    enabled: bool | None = None
    sort_order: int | None = Field(default=None, ge=0, le=100000)
    expires_at: datetime | None = None


class ExternalResourceResponse(BaseModel):
    id: int
    user_id: int
    resource_type: str
    name: str
    url: str
    prefix: str
    enabled: bool
    sort_order: int
    expires_at: datetime | None = None
    last_error: str | None = None
    model_config = {"from_attributes": True}

    @field_validator("url")
    @classmethod
    def validate_url(cls, value):
        if value is None:
            return value
        value = normalize_external_url(value)
        parsed = urlsplit(value)
        if parsed.scheme.lower() in {"http", "https"} and (parsed.username is not None or parsed.password is not None):
            raise ValueError("Credentials embedded in URLs are not allowed")
        if parsed.scheme.lower() not in _ALLOWED_SHARE_SCHEMES or not parsed.netloc:
            raise ValueError("Unsupported or invalid link")
        return value
