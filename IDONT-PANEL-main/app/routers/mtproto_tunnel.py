import base64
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
    return {"host": host, "port": port, "token": token, "pubkey": pubkey}


def _owner_only(admin: AdminDetails) -> None:
    if not admin.is_owner:
        raise HTTPException(status_code=403, detail="Only the owner can manage tunnels")


def _public(row: MTProtoTunnel, used_by: int = 0) -> dict:
    # Token and public key are never returned.
    return {"id": row.id, "name": row.name, "host": row.host, "tunnel_port": row.tunnel_port, "proxies": used_by}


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
    if (await db.execute(select(MTProtoTunnel.id).where(MTProtoTunnel.name == name))).first():
        raise HTTPException(status_code=409, detail="A tunnel with this name already exists")
    row = MTProtoTunnel(name=name, host=info["host"], tunnel_port=info["port"], token=info["token"], pubkey=info["pubkey"])
    db.add(row)
    await db.flush()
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
