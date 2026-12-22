"""Panel network listener settings (the optional second port is subscription-only)."""

import ipaddress
import socket
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator

from app.network_listener import active_subscription_port, load_subscription_listener, save_subscription_listener
from config import runtime_settings, server_settings, subscription_env_settings
from .authentication import require_owner

router = APIRouter(tags=["Network Settings"], prefix="/api/settings/network-listener")


class SubscriptionListenerUpdate(BaseModel):
    enabled: bool = False
    port: int | None = Field(default=None, ge=1, le=65535)

    @model_validator(mode="after")
    def validate_enabled_port(self):
        if self.enabled and self.port is None:
            raise ValueError("A port is required when the subscription listener is enabled")
        return self


def _effective_bind_host() -> str:
    """Mirror main.py's safe no-TLS bind-host selection for port availability checks."""
    host = server_settings.host
    if server_settings.has_ssl or server_settings.allow_insecure_http:
        return host
    try:
        resolved = socket.gethostbyname(host)
        address = ipaddress.ip_address(resolved)
        if address == ipaddress.ip_address("0.0.0.0"):
            return "localhost"
        return host if address.is_private else "localhost"
    except (ValueError, socket.gaierror):
        return "localhost"


def _response(config: dict) -> dict:
    desired_port = config["port"] if config["enabled"] else None
    active_port = active_subscription_port()
    return {
        "enabled": config["enabled"],
        "port": desired_port,
        "primary_port": server_settings.port,
        "active_port": active_port,
        "restart_required": desired_port != active_port,
        "subscription_path": f"/{subscription_env_settings.path.strip('/')}/",
        "tls_enabled": server_settings.has_ssl,
        "unix_socket_enabled": bool(server_settings.uds),
        "workers": max(1, server_settings.workers),
        "debug": runtime_settings.debug,
    }


@router.get("")
async def get_subscription_listener(_: object = Depends(require_owner)):
    try:
        return _response(load_subscription_listener())
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.put("")
async def update_subscription_listener(
    payload: SubscriptionListenerUpdate,
    _: object = Depends(require_owner),
):
    if payload.enabled:
        if server_settings.uds:
            raise HTTPException(status_code=409, detail="The second TCP listener cannot be enabled while UVICORN_UDS is configured.")
        if max(1, server_settings.workers) != 1:
            raise HTTPException(status_code=409, detail="The subscription-only listener requires UVICORN_WORKERS=1.")
        if runtime_settings.debug:
            raise HTTPException(status_code=409, detail="Disable DEBUG/auto-reload before enabling the subscription-only listener.")
        if payload.port == server_settings.port:
            raise HTTPException(status_code=422, detail="The subscription port must differ from the main Panel port.")
        if payload.port != active_subscription_port():
            probe = None
            try:
                bind_host = _effective_bind_host()
                address_family = socket.AF_INET6 if ":" in bind_host else socket.AF_INET
                probe = socket.create_server((bind_host, payload.port), family=address_family, backlog=1, reuse_port=False)
            except OSError as exc:
                raise HTTPException(status_code=409, detail=f"Port {payload.port} is unavailable: {exc}") from exc
            finally:
                if probe is not None:
                    probe.close()
    try:
        save_subscription_listener(payload.enabled, payload.port)
        return _response(load_subscription_listener())
    except OSError as exc:
        raise HTTPException(status_code=500, detail=f"Could not persist network settings: {exc}") from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
