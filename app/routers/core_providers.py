"""One-click outbound providers (Cloudflare WARP, NordVPN) for the core editor.

Nothing is persisted here: the editor adds the returned WireGuard settings to the
core draft, and the admin saves the core as usual.
"""

import base64
import contextlib
from datetime import datetime, timezone

import httpx
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from app.models.admin import AdminDetails

from .authentication import require_permission

router = APIRouter(tags=["Core"], prefix="/api/core/providers")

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
