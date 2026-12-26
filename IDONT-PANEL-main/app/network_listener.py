"""Persistent configuration for the optional subscription-only TCP listener."""

from __future__ import annotations

import ipaddress
import json
import os
import re
import tempfile
from contextvars import ContextVar, Token
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit


_request_base_url: ContextVar[str | None] = ContextVar("idontpanel_request_base_url", default=None)


def set_request_base_url(value: str | None) -> Token:
    return _request_base_url.set(value)


def reset_request_base_url(token: Token) -> None:
    _request_base_url.reset(token)


def get_request_base_url() -> str | None:
    return _request_base_url.get()


def request_base_url_from_scope(scope: dict) -> str | None:
    """Build a safe scheme/authority prefix from an incoming HTTP ASGI scope."""
    if scope.get("type") != "http":
        return None
    headers = {key.lower(): value for key, value in scope.get("headers", [])}
    raw_host = headers.get(b"host", b"").decode("latin-1").strip()
    if not raw_host:
        server = scope.get("server")
        if not server or not server[0]:
            return None
        host = str(server[0])
        raw_host = f"[{host}]" if ":" in host and not host.startswith("[") else host
        if len(server) > 1 and server[1]:
            raw_host = f"{raw_host}:{int(server[1])}"
    try:
        parsed = urlsplit(f"//{raw_host}")
        hostname = parsed.hostname
        if not hostname or parsed.username is not None or parsed.password is not None:
            return None
        # Accessing .port also validates malformed/out-of-range port values.
        port = parsed.port
        if parsed.path or parsed.query or parsed.fragment:
            return None
        try:
            ipaddress.ip_address(hostname)
            authority_host = f"[{hostname}]" if ":" in hostname else hostname
        except ValueError:
            if not re.fullmatch(r"[A-Za-z0-9.-]+", hostname):
                return None
            authority_host = hostname
        authority = f"{authority_host}:{port}" if port is not None else authority_host
    except ValueError:
        return None
    scheme = str(scope.get("scheme", "http")).lower()
    if scheme not in {"http", "https"}:
        return None
    return f"{scheme}://{authority}"


def network_config_path() -> Path:
    return Path(os.getenv("IDONTPANEL_NETWORK_CONFIG", "/var/lib/pasarguard/network-settings.json"))


def load_subscription_listener() -> dict[str, Any]:
    """Load desired listener state; a persisted UI choice takes precedence over env defaults."""
    path = network_config_path()
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise RuntimeError(f"Cannot read subscription listener configuration at {path}: {exc}") from exc
        if not isinstance(data, dict) or not isinstance(data.get("enabled"), bool):
            raise RuntimeError(f"Invalid subscription listener configuration at {path}")
        port = data.get("port")
        if data["enabled"] and (not isinstance(port, int) or isinstance(port, bool) or not 1 <= port <= 65535):
            raise RuntimeError(f"Invalid subscription listener port in {path}")
        return {"enabled": data["enabled"], "port": port if data["enabled"] else None}

    raw_port = os.getenv("IDONTPANEL_SUBSCRIPTION_PORT", "").strip()
    if not raw_port:
        return {"enabled": False, "port": None}
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise RuntimeError("IDONTPANEL_SUBSCRIPTION_PORT must be an integer") from exc
    if not 1 <= port <= 65535:
        raise RuntimeError("IDONTPANEL_SUBSCRIPTION_PORT must be between 1 and 65535")
    return {"enabled": True, "port": port}


def save_subscription_listener(enabled: bool, port: int | None) -> None:
    path = network_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"enabled": bool(enabled), "port": int(port) if enabled and port is not None else None}
    fd, temporary = tempfile.mkstemp(prefix=".network-settings-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, ensure_ascii=False, separators=(",", ":"))
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(temporary, 0o600)
        os.replace(temporary, path)
    except Exception:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


def active_subscription_port() -> int | None:
    raw = os.getenv("IDONTPANEL_ACTIVE_SUBSCRIPTION_PORT", "").strip()
    if not raw and not network_config_path().exists():
        # Before the UI has persisted a choice, the legacy environment value may be active.
        raw = os.getenv("IDONTPANEL_SUBSCRIPTION_PORT", "").strip()
    try:
        value = int(raw) if raw else None
    except ValueError:
        return None
    return value if value and 1 <= value <= 65535 else None


def apply_subscription_port(url_prefix: str, port: int | None, *, replace_existing: bool = False) -> str:
    """Apply the subscription listener port to an absolute URL prefix.

    Explicit ports in configured prefixes are preserved by default. A request-derived
    origin may opt in to replacing its inbound listener port with the subscription port.
    """
    if not url_prefix or not port or "://" not in url_prefix:
        return url_prefix
    try:
        parsed = urlsplit(url_prefix)
        hostname = parsed.hostname
        if not hostname or parsed.scheme not in {"http", "https"}:
            return url_prefix
        # Configured URLs may intentionally use a reverse-proxy/custom port.
        # Request-derived origins, however, must switch from the primary listener
        # to the subscription-only listener when one is active.
        if parsed.port is not None and not replace_existing:
            return url_prefix
        host = f"[{hostname}]" if ":" in hostname else hostname
        userinfo = ""
        if parsed.username is not None:
            userinfo = parsed.username
            if parsed.password is not None:
                userinfo += f":{parsed.password}"
            userinfo += "@"
        netloc = f"{userinfo}{host}:{int(port)}"
        return urlunsplit((parsed.scheme, netloc, parsed.path, parsed.query, parsed.fragment))
    except (ValueError, TypeError):
        return url_prefix
