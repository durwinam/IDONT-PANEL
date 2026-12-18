"""One-click outbound providers (Cloudflare WARP, NordVPN) for the core editor.

Nothing is persisted here: the editor adds the returned WireGuard settings to the
core draft, and the admin saves the core as usual.
"""

import asyncio
import base64
import contextlib
import copy
import ipaddress
import re
from datetime import datetime, timezone

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator

from app.db import AsyncSession, get_db
from app.db.models import CoreConfig, CoreType
from app.models.admin import AdminDetails
from app.models.core import CoreCreate
from app.operation import OperatorType
from app.operation.core import CoreOperation

from .authentication import require_permission

router = APIRouter(tags=["Core"], prefix="/api/core/providers")
core_operator = CoreOperation(operator_type=OperatorType.API)

WARP_REG_URL = "https://api.cloudflareclient.com/v0a2158/reg"
NORD_API = "https://api.nordvpn.com/v1"
ALL_TRAFFIC = ["0.0.0.0/0", "::/0"]
# An IP literal: the tunnel must not depend on the node resolving (or picking IPv6 for) a hostname.
WARP_ENDPOINT = "162.159.192.1:2408"


class NordRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256, pattern=r"^[A-Za-z0-9]+$")
    country_id: int | None = Field(default=None, ge=1)


async def _request(method: str, url: str, **kwargs):
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json()
    except httpx.HTTPStatusError as exc:
        code = exc.response.status_code
        # Never forward 401: the dashboard would treat it as an expired admin session.
        detail = "Provider rejected the token" if code in (401, 403) else f"Provider returned HTTP {code}"
        raise HTTPException(status_code=502, detail=detail) from None
    except (httpx.HTTPError, ValueError):
        raise HTTPException(status_code=502, detail="Could not reach the provider") from None


@router.post("/warp")
async def create_warp(_: AdminDetails = Depends(require_permission("cores", "update"))):
    key = X25519PrivateKey.generate()
    private = key.private_bytes(
        serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption()
    )
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    data = await _request(
        "POST",
        WARP_REG_URL,
        headers={"CF-Client-Version": "a-6.10-2158", "User-Agent": "okhttp/3.12.1"},
        json={
            "key": base64.b64encode(public).decode(),
            "tos": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "type": "Android",
            "model": "PC",
            "locale": "en_US",
            "install_id": "",
            "fcm_token": "",
        },
    )
    try:
        device = data.get("result", data)
        config = device["config"]
        # A freshly registered device can have WARP switched off, which leaves a tunnel that never passes traffic.
        if device.get("id") and device.get("token"):
            with contextlib.suppress(HTTPException):
                await _request(
                    "PATCH",
                    f"{WARP_REG_URL}/{device['id']}",
                    headers={"CF-Client-Version": "a-6.10-2158", "User-Agent": "okhttp/3.12.1",
                             "Authorization": f"Bearer {device['token']}"},
                    json={"warp_enabled": True},
                )
        addresses = config["interface"]["addresses"]
        return {
            "secretKey": base64.b64encode(private).decode(),
            "address": [f"{addresses['v4']}/32", f"{addresses['v6']}/128"],
            "reserved": list(base64.b64decode(config["client_id"])),
            "mtu": 1280,
            "noKernelTun": True,
            # Xray >= v26.9.30 dropped domainStrategy; DNS inside the tunnel is set here (IP literals only).
            "remoteDNS": ["1.1.1.1", "1.0.0.1"],
            "peers": [
                {
                    "publicKey": config["peers"][0]["public_key"],
                    "endpoint": WARP_ENDPOINT,
                    "keepAlive": 25,
                    "allowedIPs": ALL_TRAFFIC,
                }
            ],
        }
    except (KeyError, IndexError, TypeError, ValueError):
        raise HTTPException(status_code=502, detail="Unexpected response from WARP") from None


@router.get("/nord/countries")
async def nord_countries(_: AdminDetails = Depends(require_permission("cores", "update"))):
    data = await _request("GET", f"{NORD_API}/servers/countries")
    return [{"id": item["id"], "name": item["name"]} for item in data]


@router.post("/nord")
async def create_nord(payload: NordRequest, _: AdminDetails = Depends(require_permission("cores", "update"))):
    credentials = await _request("GET", f"{NORD_API}/users/services/credentials", auth=("token", payload.token))
    private = credentials.get("nordlynx_private_key")
    if not private:
        raise HTTPException(status_code=502, detail="This account has no NordLynx key")
    params = {"filters[servers_technologies][identifier]": "wireguard_udp", "limit": 1}
    if payload.country_id:
        params["filters[country_id]"] = payload.country_id
    servers = await _request("GET", f"{NORD_API}/servers/recommendations", params=params)
    try:
        server = servers[0]
        public = next(
            meta["value"]
            for tech in server["technologies"]
            if tech["identifier"] == "wireguard_udp"
            for meta in tech["metadata"]
            if meta["name"] == "public_key"
        )
        return {
            "secretKey": private,
            "address": ["10.5.0.2/32"],
            "mtu": 1420,
            "noKernelTun": True,
            "peers": [{"publicKey": public, "endpoint": f"{server['hostname']}:51820", "allowedIPs": ["0.0.0.0/0"]}],
        }
    except (KeyError, IndexError, TypeError, StopIteration):
        raise HTTPException(status_code=502, detail="No WireGuard server found for this country") from None


class NeoExitApplyRequest(BaseModel):
    core_id: int = Field(ge=1)
    host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    inbound_tags: list[str] = Field(min_length=1, max_length=128)
    outbound_tag: str = Field(default="neoexit", min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    username: str | None = Field(default=None, max_length=128)
    password: str | None = Field(default=None, max_length=256)

    @field_validator("host")
    @classmethod
    def validate_host(cls, value: str) -> str:
        value = value.strip().rstrip(".")
        if not value or any(ch.isspace() for ch in value) or "/" in value:
            raise ValueError("Invalid SOCKS host")
        try:
            ipaddress.ip_address(value)
            return value
        except ValueError:
            if not re.fullmatch(r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", value):
                raise ValueError("Invalid SOCKS host")
            return value.lower()

    @model_validator(mode="after")
    def validate_credentials_and_tags(self):
        if bool(self.username) != bool(self.password):
            raise ValueError("Both SOCKS username and password must be supplied together")
        self.inbound_tags = list(dict.fromkeys(x.strip() for x in self.inbound_tags if x.strip()))
        if not self.inbound_tags:
            raise ValueError("At least one inbound tag is required")
        return self


@router.post("/neoexit/apply")
async def apply_neoexit_outbound(
    payload: NeoExitApplyRequest,
    admin: AdminDetails = Depends(require_permission("cores", "update")),
    db: AsyncSession = Depends(get_db),
):
    """Attach an already-installed NeoExit SOCKS5 listener to an Xray core.

    NeoExit remains an independently managed service. This operation only updates
    the selected Xray core and its inbound routing; it never installs software or
    edits the panel's installer/updater.
    """
    core = await db.get(CoreConfig, payload.core_id)
    if core is None:
        raise HTTPException(status_code=404, detail="Core configuration not found")
    if core.type != CoreType.xray:
        raise HTTPException(status_code=409, detail="NeoExit integration currently supports Xray cores only")

    config = copy.deepcopy(core.config or {})
    inbounds = config.get("inbounds")
    outbounds = config.setdefault("outbounds", [])
    routing = config.setdefault("routing", {})
    rules = routing.setdefault("rules", [])
    if not isinstance(inbounds, list) or not isinstance(outbounds, list) or not isinstance(rules, list):
        raise HTTPException(status_code=422, detail="Core config has an invalid inbounds/outbounds/routing structure")
    available_tags = {x.get("tag") for x in inbounds if isinstance(x, dict) and isinstance(x.get("tag"), str)}
    missing = sorted(set(payload.inbound_tags) - available_tags)
    if missing:
        raise HTTPException(status_code=422, detail={"message": "Unknown inbound tags", "missing": missing})

    # Confirm that the configured listener is reachable before changing the core.
    try:
        _, writer = await asyncio.wait_for(asyncio.open_connection(payload.host, payload.port), timeout=3.0)
        writer.close()
        await writer.wait_closed()
    except (OSError, asyncio.TimeoutError) as exc:
        raise HTTPException(
            status_code=502,
            detail=f"NeoExit SOCKS listener is not reachable at {payload.host}:{payload.port}",
        ) from exc

    matching = [x for x in outbounds if isinstance(x, dict) and x.get("tag") == payload.outbound_tag]
    if len(matching) > 1:
        raise HTTPException(
            status_code=409,
            detail="Core contains duplicate outbound tags; resolve them before applying NeoExit",
        )
    existing = matching[0] if matching else None
    if existing is not None and existing.get("protocol") != "socks":
        raise HTTPException(
            status_code=409,
            detail=f"Outbound tag '{payload.outbound_tag}' is already used by a non-SOCKS outbound",
        )
    outbound = {
        "tag": payload.outbound_tag,
        "protocol": "socks",
        "settings": {"servers": [{"address": payload.host, "port": payload.port}]},
    }
    if payload.username:
        outbound["settings"]["servers"][0]["users"] = [{"user": payload.username, "pass": payload.password}]
    if existing is None:
        outbounds.append(outbound)
    else:
        existing.clear()
        existing.update(outbound)

    # Idempotently replace only this integration's inbound rule. Keep explicit
    # blocking rules first and put the new rule before any catch-all rule.
    rules[:] = [r for r in rules if not (isinstance(r, dict) and r.get("outboundTag") == payload.outbound_tag)]
    new_rule = {"type": "field", "inboundTag": payload.inbound_tags, "outboundTag": payload.outbound_tag}
    # Preserve leading explicit block rules, then route the selected inbounds
    # before ordinary domain/direct/catch-all rules. This prevents a catch-all
    # from shadowing the NeoExit rule while retaining deliberate deny rules.
    insert_at = 0
    for rule in rules:
        if not isinstance(rule, dict):
            break
        outbound_tag = str(rule.get("outboundTag", "")).lower()
        if outbound_tag in {"block", "blocked", "blackhole"} or rule.get("protocol") == ["bittorrent"]:
            insert_at += 1
            continue
        break
    rules.insert(insert_at, new_rule)

    try:
        update = CoreCreate(
            name=core.name,
            config=config,
            type=core.type,
            exclude_inbound_tags=set(core.exclude_inbound_tags or []),
            fallbacks_inbound_tags=set(core.fallbacks_inbound_tags or []),
        )
        result = await core_operator.modify_core(db, core.id, update, admin)
    except Exception as exc:
        await db.rollback()
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(status_code=422, detail=f"Could not apply NeoExit outbound: {exc}") from exc

    return {
        "ok": True, "core_id": core.id, "core_name": core.name,
        "outbound_tag": payload.outbound_tag,
        "host": payload.host,
        "port": payload.port,
        "inbound_tags": payload.inbound_tags,
        "live_on_nodes": result.live_on_nodes,
        "message": "NeoExit SOCKS outbound and inbound routing were saved to the selected Xray core.",
    }
