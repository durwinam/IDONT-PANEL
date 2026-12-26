import base64
import ipaddress
import json
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db import AsyncSession, get_db
from app.db.models import AdminAuditLog, AdminMTProtoProxy, MTProtoTunnel
from app.models.admin import AdminDetails
from .authentication import get_current

router = APIRouter(tags=["MTProto Tunnels"], prefix="/api/mtproto-tunnels")

LINK_PREFIX = "idont-tunnel://v1/"
_HOST = re.compile(r"^[A-Za-z0-9.-]{1,253}$")
_TOKEN = re.compile(r"^[A-Za-z0-9_-]{16,128}$")
_PUBKEY = re.compile(r"^[A-Za-z0-9+/=_-]{20,128}$")
_FORWARD_NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,30}$")
_PRIVATE_NAMES = {"localhost", "localhost.localdomain"}


def parse_forwards(value) -> dict[int, str]:
    """Parse the "port:name port:name" list; invalid entries are ignored."""
    out: dict[int, str] = {}
    for item in str(value or "").split()[:64]:
        port, _, name = item.partition(":")
        if port.isdigit() and 1 <= int(port) <= 65535:
            name = name or f"fwd-{port}"
            if _FORWARD_NAME.match(name):
                out[int(port)] = name
    return out


def format_forwards(forwards: dict[int, str]) -> str:
    text = ""
    for port, name in forwards.items():
        item = f"{port}:{name}"
        if len(text) + len(item) + 1 > 1024:
            break
        text = f"{text} {item}".strip()
    return text


def _is_private_host(host: str) -> bool:
    if host.lower().rstrip(".") in _PRIVATE_NAMES:
        return True
    try:
        return not ipaddress.ip_address(host).is_global
    except ValueError:
        return False


class TunnelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    link: str = Field(min_length=20, max_length=2048)


def parse_tunnel_link(link: str) -> dict:
    """Decode and validate an idont-tunnel://v1/<base64url(JSON)> link produced by the Iran-side script."""
    text = (link or "").strip()
    if not text.startswith(LINK_PREFIX):
        raise HTTPException(status_code=422, detail="Not an idont-tunnel link")
    raw = text[len(LINK_PREFIX):]
    try:
        data = json.loads(base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)))
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Tunnel link cannot be decoded") from exc
    if not isinstance(data, dict) or data.get("v") != 1 or data.get("engine") != "rathole":
        raise HTTPException(status_code=422, detail="Unsupported tunnel link version or engine")
    host, port, token, pubkey = data.get("host"), data.get("port"), data.get("token"), data.get("pubkey")
    if not (isinstance(host, str) and _HOST.match(host)):
        raise HTTPException(status_code=422, detail="Tunnel link has an invalid host")
    if not (isinstance(port, int) and not isinstance(port, bool) and 1 <= port <= 65535):
        raise HTTPException(status_code=422, detail="Tunnel link has an invalid port")
    if not (isinstance(token, str) and _TOKEN.match(token)) or not (isinstance(pubkey, str) and _PUBKEY.match(pubkey)):
        raise HTTPException(status_code=422, detail="Tunnel link has invalid credentials")
    if _is_private_host(host):
        raise HTTPException(status_code=422, detail="Tunnel host must be a public address")
    return {"host": host, "port": port, "token": token, "pubkey": pubkey, "forwards": parse_forwards(data.get("forwards"))}


async def upsert_tunnel(db: AsyncSession, link: str, name: str | None = None) -> MTProtoTunnel:
    """Return the tunnel described by a link, creating it or refreshing its forwards. Does not commit."""
    info = parse_tunnel_link(link)
    rows = (await db.execute(select(MTProtoTunnel).where(
        MTProtoTunnel.host == info["host"], MTProtoTunnel.tunnel_port == info["port"]))).scalars().all()
    row = next((r for r in rows if r.token == info["token"] and r.pubkey == info["pubkey"]), None)
    if row is None:
        base = (name or f"{info['host']}:{info['port']}")[:118]
        unique, n = base, 2
        while (await db.execute(select(MTProtoTunnel.id).where(MTProtoTunnel.name == unique))).first():
            unique, n = f"{base} ({n})", n + 1
        row = MTProtoTunnel(name=unique, host=info["host"], tunnel_port=info["port"], token=info["token"], pubkey=info["pubkey"])
        db.add(row)
    if info["forwards"]:
        row.forwards = format_forwards(info["forwards"])
    await db.flush()
    return row


def _owner_only(admin: AdminDetails) -> None:
    if not admin.is_owner:
        raise HTTPException(status_code=403, detail="Only the owner can manage tunnels")


def _public(row: MTProtoTunnel, used_by: int = 0) -> dict:
    # Token and public key are never returned.
    return {"id": row.id, "name": row.name, "host": row.host, "tunnel_port": row.tunnel_port, "proxies": used_by,
            "forwards": [{"port": p, "name": n} for p, n in parse_forwards(row.forwards).items()]}


@router.get("")
async def list_tunnels(db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    _owner_only(admin)
    rows = (await db.execute(select(MTProtoTunnel).order_by(MTProtoTunnel.id))).scalars().all()
    out = []
    for row in rows:
        used = (await db.execute(select(AdminMTProtoProxy.id).where(AdminMTProtoProxy.tunnel_id == row.id))).scalars().all()
        out.append(_public(row, len(used)))
    return out


@router.post("", status_code=201)
async def create_tunnel(payload: TunnelCreate, request: Request, db: AsyncSession = Depends(get_db),
                        admin: AdminDetails = Depends(get_current)):
    _owner_only(admin)
    info = parse_tunnel_link(payload.link)
    name = payload.name.strip()
    info = parse_tunnel_link(payload.link)
    taken = (await db.execute(select(MTProtoTunnel).where(MTProtoTunnel.name == name))).scalars().first()
    if taken and (taken.token != info["token"] or taken.host != info["host"]):
        raise HTTPException(status_code=409, detail="A tunnel with this name already exists")
    row = await upsert_tunnel(db, payload.link, name)
    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action="mtproto.tunnel.create",
        resource_type="mtproto_tunnel", resource_id=str(row.id), details={"name": name, "host": row.host},
        ip_address=(request.client.host if request.client else "Unknown"), success=True,
    ))
    await db.commit()
    return _public(row)


@router.delete("/{tunnel_id}", status_code=204)
async def delete_tunnel(tunnel_id: int, request: Request, db: AsyncSession = Depends(get_db),
                        admin: AdminDetails = Depends(get_current)):
    _owner_only(admin)
    row = await db.get(MTProtoTunnel, tunnel_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Tunnel not found")
    if (await db.execute(select(AdminMTProtoProxy.id).where(AdminMTProtoProxy.tunnel_id == tunnel_id))).first():
        raise HTTPException(status_code=409, detail="Tunnel is used by proxies; switch them to direct first")
    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action="mtproto.tunnel.delete",
        resource_type="mtproto_tunnel", resource_id=str(row.id), details={"name": row.name},
        ip_address=(request.client.host if request.client else "Unknown"), success=True,
    ))
    await db.delete(row)
    await db.commit()
