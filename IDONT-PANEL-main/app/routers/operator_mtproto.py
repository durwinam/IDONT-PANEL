import asyncio
import random
import ipaddress
import re
from urllib.parse import urlencode
from datetime import UTC, datetime, time as datetime_time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm.attributes import flag_modified

from app.db import AsyncSession, get_db
from app.db.models import Admin, AdminAuditLog, AdminMTProtoProxy, CoreConfig, MTProtoTunnel, Node, NodeStatus, Settings
from app.models.admin import AdminDetails
from app.node.mtproto import mtproto_request
from app.node.mtproto_endpoint import effective_port
from app.subscription.external_resources import invalidate_admin_subscription_links, invalidate_all_subscription_links
from .authentication import get_current

router = APIRouter(tags=["My MTProto Proxies"], prefix="/api/my-mtproto-proxies")


class OperatorMTProtoCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    port: int = Field(ge=1, le=65535)
    domain: str = Field(min_length=3, max_length=253)
    quota: str | None = Field(default=None, max_length=32)
    expires: str | None = Field(default=None, max_length=64)
    quota_reset: str = Field(default="none", pattern="^(none|monthly)$")


class OperatorMTProtoLimits(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    quota: str | None = Field(default=None, max_length=32)
    expires: str | None = Field(default=None, max_length=64)
    quota_reset: str | None = Field(default=None, pattern="^(none|monthly)$")


class OperatorMTProtoAdTag(BaseModel):
    ad_tag: str | None = Field(default=None, max_length=4096)


_AD_TAG_RE = re.compile(r"(?<![0-9a-fA-F])[0-9a-fA-F]{32}(?![0-9a-fA-F])")


def _clean_ad_tag(value: str | None) -> str | None:
    """Accept a bare tag or the whole @MTProxybot reply; empty clears the tag."""
    text = (value or "").strip()
    if not text:
        return None
    found = _AD_TAG_RE.findall(text)
    if len(set(t.lower() for t in found)) != 1:
        raise HTTPException(status_code=422, detail="Ad tag must contain exactly one 32-character hex tag")
    return found[0].lower()


class OperatorMTProtoConnection(BaseModel):
    mode: str = Field(pattern="^(direct|tunnel)$")
    tunnel_id: int | None = None
    forward_port: int | None = Field(default=None, ge=1, le=65535)
    forward_name: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_-]{0,30}$")


class OperatorMTProtoEnabled(BaseModel):
    enabled: bool


async def _check_access(admin: AdminDetails):
    if not admin.is_owner and not admin.mtproto_operator_enabled:
        raise HTTPException(status_code=403, detail="MTProto operator management is disabled for this account")


def _quota_bytes(value: str | None) -> int | None:
    if not value:
        return None
    match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*(B|KB|MB|GB|TB)\s*", value, re.I)
    if not match:
        raise HTTPException(status_code=422, detail="Quota must use B, KB, MB, GB or TB")
    scale = {"B": 1, "KB": 1024, "MB": 1024**2, "GB": 1024**3, "TB": 1024**4}[match.group(2).upper()]
    return int(float(match.group(1)) * scale)


def _expiry(value: str | None):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)
    except ValueError:
        try:
            return datetime.combine(datetime.strptime(value, "%Y-%m-%d").date(), datetime_time.max, tzinfo=UTC)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Expiry must be YYYY-MM-DD or an ISO datetime") from exc


def _validate_public_address(value: str) -> str:
    value = value.strip().rstrip(".")
    if not value or len(value) > 253 or any(ch.isspace() for ch in value):
        raise HTTPException(status_code=422, detail="Public address must be a public IP address or DNS name")
    try:
        parsed = ipaddress.ip_address(value)
        if not parsed.is_global:
            raise HTTPException(status_code=422, detail="Public IP address must be globally routable")
        return str(parsed)
    except ValueError:
        pass
    if not re.fullmatch(r"(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}", value):
        raise HTTPException(status_code=422, detail="Public address must be a valid DNS name")
    return value.lower()


async def _select_node(db: AsyncSession) -> Node:
    candidates = list((await db.scalars(
        select(Node).where(Node.status == NodeStatus.connected).order_by(Node.last_seen_at.desc())
    )).all())
    random.SystemRandom().shuffle(candidates)
    for node in candidates:
        try:
            await mtproto_request(node, "GET", "/mtproto/inbounds")
            return node
        except HTTPException:
            continue
    raise HTTPException(status_code=503, detail="No connected Node with a healthy MTProto service is available")


async def _get_owned_proxy(db: AsyncSession, proxy_id: int, admin: AdminDetails) -> AdminMTProtoProxy:
    row = await db.scalar(select(AdminMTProtoProxy).where(
        AdminMTProtoProxy.id == proxy_id,
        *([] if admin.is_owner else [AdminMTProtoProxy.admin_id == admin.id]),
    ))
    if row is None:
        raise HTTPException(status_code=404, detail="MTProto proxy not found")
    return row


@router.get("")
async def list_my_mtproto_proxies(db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_access(admin)
    query = select(AdminMTProtoProxy).order_by(AdminMTProtoProxy.created_at.desc())
    if not admin.is_owner:
        query = query.where(AdminMTProtoProxy.admin_id == admin.id)
    rows = (await db.scalars(query)).all()
    node_ids = {row.node_id for row in rows}
    nodes = {n.id: n for n in (await db.scalars(select(Node).where(Node.id.in_(node_ids)))).all()} if node_ids else {}
    dead_nodes: set[int] = set()
    sem = asyncio.Semaphore(8)

    async def build(row):
        item = {
            "id": row.id, "name": row.name, "node_id": row.node_id,
            "public_host": row.public_host, "port": effective_port(row), "node_port": row.port,
            "connection": "tunnel" if row.tunnel_id else "direct", "forward_name": row.forward_name, "secret": row.secret,
            "enabled": row.enabled, "data_limit": row.data_limit, "expire_at": row.expire_at,
            "ad_tag": row.ad_tag, "used_bytes": 0, "connections": 0,
        }
        node = nodes.get(row.node_id)
        if node is None or row.node_id in dead_nodes:
            item["node_status"] = "unavailable"
            return item
        try:
            async with sem:
                inbound = await mtproto_request(node, "GET", f"/mtproto/inbounds/{row.node_proxy_id}")
                clients = inbound.get("clients") or []
                if clients:
                    stats = await mtproto_request(node, "GET", f"/mtproto/inbounds/{row.node_proxy_id}/stats")
                    user_stats = (stats.get("users") or {}).get(clients[0].get("id"), {})
                    item["used_bytes"] = user_stats.get("quota_used", (user_stats.get("bytes_in", 0) + user_stats.get("bytes_out", 0)))
                    item["connections"] = user_stats.get("connections", 0)
        except Exception:
            dead_nodes.add(row.node_id)
            item["node_status"] = "unavailable"
        return item

    return list(await asyncio.gather(*(build(row) for row in rows)))


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_my_mtproto_proxy(
    payload: OperatorMTProtoCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(get_current),
):
    await _check_access(admin)

    # Serialize creation per account and enforce the agreed one-proxy-at-a-time
    # rule in the database transaction (not only in the UI). Deleting the row
    # releases the slot so the operator can create a replacement.
    locked_admin = await db.scalar(select(Admin).where(Admin.id == admin.id).with_for_update())
    if locked_admin is None:
        raise HTTPException(status_code=404, detail="Admin account not found")
    existing_count = await db.scalar(
        select(func.count(AdminMTProtoProxy.id)).where(AdminMTProtoProxy.admin_id == admin.id)
    )
    if existing_count:
        raise HTTPException(
            status_code=409,
            detail="Only one MTProto proxy can exist for this account at a time. Delete the existing proxy first.",
        )

    node = await _select_node(db)
    public_host = node.address
    _srow = await db.scalar(select(Settings))
    _general = (_srow.general if _srow else None) or {}
    _override = (_general.get("mtproto_node_public_address") or {}).get(str(node.id)) or _general.get("mtproto_default_public_address")
    if _override:
        public_host = _override
    if public_host.strip().lower() in {"127.0.0.1", "localhost", "::1", "0.0.0.0"}:
        public_host = request.url.hostname or ""
    if not public_host:
        raise HTTPException(status_code=409, detail="Could not resolve a public address for the selected Node")
    try:
        public_ip = ipaddress.ip_address(public_host)
    except ValueError:
        public_ip = None
    if public_ip is not None and not public_ip.is_global:
        raise HTTPException(status_code=409, detail="Selected Node has no public address. Configure its public domain/IP before creating an operator proxy.")

    inbound = await mtproto_request(node, "POST", "/mtproto/inbounds", {
        "name": payload.name, "listen_host": "0.0.0.0", "public_host": public_host,
        "port": payload.port, "domain": payload.domain, "enabled": False,
    })
    try:
        created = await mtproto_request(node, "POST", f"/mtproto/inbounds/{inbound['id']}/clients", {
            "name": payload.name, "enabled": True, "quota": payload.quota or None,
            "expires": payload.expires or None, "quota_reset": payload.quota_reset,
        })
        final_inbound = created if isinstance(created, dict) and created.get("clients") else await mtproto_request(node, "GET", f"/mtproto/inbounds/{inbound['id']}")
        clients = final_inbound.get("clients") or []
        if not clients or not clients[0].get("secret"):
            raise HTTPException(status_code=502, detail="Node did not return a valid MTProto client secret")
        client = clients[0]
        # The inbound is created disabled so an empty listener is never exposed.
        # Start it only after the client and secret have been verified on the Node.
        await mtproto_request(node, "PUT", f"/mtproto/inbounds/{inbound['id']}", {
            "name": payload.name,
            "listen_host": "0.0.0.0",
            "public_host": public_host,
            "port": payload.port,
            "domain": payload.domain,
            "enabled": True,
        })
        row = AdminMTProtoProxy(
            admin_id=admin.id, node_id=node.id, node_proxy_id=str(inbound["id"]),
            name=payload.name, public_host=public_host, port=payload.port, secret=client["secret"],
            enabled=True, data_limit=_quota_bytes(payload.quota), expire_at=_expiry(payload.expires),
        )
        db.add(row)
        await db.commit()
        await db.refresh(row)
        invalidate_all_subscription_links() if admin.is_owner else invalidate_admin_subscription_links(admin.id)
        return {"id": row.id, "name": row.name, "public_host": row.public_host, "port": row.port, "secret": row.secret, "enabled": row.enabled, "node_id": row.node_id, "ad_tag": row.ad_tag}
    except Exception:
        await db.rollback()
        try:
            await mtproto_request(node, "DELETE", f"/mtproto/inbounds/{inbound['id']}")
        except Exception:
            pass
        raise


@router.patch("/{proxy_id}/public-address")
async def update_mtproto_public_address(
    proxy_id: int,
    payload: dict,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(get_current),
):
    """Owner-only public endpoint override; representatives cannot change connection addresses."""
    if not admin.is_owner:
        raise HTTPException(status_code=403, detail="Only the Owner can change an MTProto public address")
    public_host = _validate_public_address(str(payload.get("public_address", "")))
    row = await _get_owned_proxy(db, proxy_id, admin)
    if row.tunnel_id:
        raise HTTPException(status_code=409, detail="This proxy uses a tunnel; switch it to direct before changing the address")
    node = await db.get(Node, row.node_id)
    if node is None:
        raise HTTPException(status_code=409, detail="Proxy Node no longer exists")
    inbound = await mtproto_request(node, "GET", f"/mtproto/inbounds/{row.node_proxy_id}")
    if not inbound:
        raise HTTPException(status_code=409, detail="MTProto inbound is missing on Node")
    await mtproto_request(node, "PUT", f"/mtproto/inbounds/{row.node_proxy_id}", {
        "name": row.name,
        "listen_host": inbound.get("listen_host") or "0.0.0.0",
        "public_host": public_host,
        "port": row.port,
        "domain": inbound.get("domain") or public_host,
        "enabled": bool(inbound.get("enabled", row.enabled)),
    })
    old_host = row.public_host
    row.public_host = public_host
    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action="mtproto.public_address.update",
        resource_type="mtproto_proxy", resource_id=str(row.id),
        details={"old_public_address": old_host, "new_public_address": public_host, "node_id": row.node_id},
        ip_address=(request.client.host if request.client else "Unknown"), success=True,
    ))
    await db.commit()
    invalidate_all_subscription_links()
    query = urlencode({"server": row.public_host, "port": effective_port(row), "secret": row.secret})
    return {
        "id": row.id,
        "public_address": row.public_host,
        "tg_uri": f"tg://proxy?{query}",
        "telegram_url": f"https://t.me/proxy?{query}",
    }


@router.put("/{proxy_id}/limits")
async def update_my_mtproto_proxy_limits(proxy_id: int, payload: OperatorMTProtoLimits, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_access(admin)
    row = await _get_owned_proxy(db, proxy_id, admin)
    node = await db.get(Node, row.node_id)
    if node is None:
        raise HTTPException(status_code=409, detail="Proxy Node no longer exists")
    inbound = await mtproto_request(node, "GET", f"/mtproto/inbounds/{row.node_proxy_id}")
    clients = inbound.get("clients") or []
    if not clients:
        raise HTTPException(status_code=409, detail="Proxy client is missing on Node")
    client = clients[0]
    await mtproto_request(node, "PUT", f"/mtproto/inbounds/{row.node_proxy_id}/clients/{client['id']}", {
        "name": payload.name or row.name, "secret": client.get("secret"), "enabled": bool(client.get("enabled")),
        "quota": payload.quota if payload.quota is not None else (client.get("quota") or ""),
        "expires": payload.expires if payload.expires is not None else (client.get("expires") or ""),
        "quota_reset": payload.quota_reset if payload.quota_reset is not None else (client.get("quota_reset") or "none"),
    })
    if payload.name is not None: row.name = payload.name
    if payload.quota is not None: row.data_limit = _quota_bytes(payload.quota)
    if payload.expires is not None: row.expire_at = _expiry(payload.expires)
    await db.commit()
    invalidate_all_subscription_links() if admin.is_owner else invalidate_admin_subscription_links(row.admin_id)
    return {"id": row.id, "name": row.name, "data_limit": row.data_limit, "expire_at": row.expire_at}


@router.put("/{proxy_id}/ad-tag")
async def set_my_mtproto_proxy_ad_tag(
    proxy_id: int,
    payload: OperatorMTProtoAdTag,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(get_current),
):
    """Set or clear the sponsor channel tag. It is saved only after the Node accepted it."""
    await _check_access(admin)
    tag = _clean_ad_tag(payload.ad_tag)
    row = await _get_owned_proxy(db, proxy_id, admin)
    node = await db.get(Node, row.node_id)
    if node is None:
        raise HTTPException(status_code=409, detail="Proxy Node no longer exists")
    if tag is not None:
        try:
            caps = await mtproto_request(node, "GET", "/mtproto/capabilities")
        except Exception:
            caps = None
        if not (isinstance(caps, dict) and caps.get("ad_tag")):
            raise HTTPException(status_code=501, detail="This Node's MTProto engine does not support sponsor tags yet")
    inbound = await mtproto_request(node, "GET", f"/mtproto/inbounds/{row.node_proxy_id}")
    if not inbound:
        raise HTTPException(status_code=409, detail="MTProto inbound is missing on Node")
    try:
        await mtproto_request(node, "PUT", f"/mtproto/inbounds/{row.node_proxy_id}", {
            "name": row.name,
            "listen_host": inbound.get("listen_host") or "0.0.0.0",
            "public_host": inbound.get("public_host") or row.public_host,
            "port": row.port,
            "domain": inbound.get("domain") or row.public_host,
            "enabled": bool(inbound.get("enabled", row.enabled)),
            "ad_tag": tag,
        })
    except Exception as exc:
        raise HTTPException(status_code=502, detail="Node did not accept the ad tag; it was not saved") from exc
    old = row.ad_tag
    row.ad_tag = tag
    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action="mtproto.ad_tag.update",
        resource_type="mtproto_proxy", resource_id=str(row.id),
        details={"had_tag": bool(old), "has_tag": bool(tag)},
        ip_address=(request.client.host if request.client else "Unknown"), success=True,
    ))
    await db.commit()
    return {"id": row.id, "ad_tag": row.ad_tag}


@router.put("/{proxy_id}/connection")
async def set_my_mtproto_proxy_connection(
    proxy_id: int,
    payload: OperatorMTProtoConnection,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(get_current),
):
    """Switch a proxy between direct and Iran-tunnel. The Node must accept the change before it is saved."""
    if not admin.is_owner:
        raise HTTPException(status_code=403, detail="Only the Owner can change how a proxy connects")
    row = await _get_owned_proxy(db, proxy_id, admin)
    node = await db.get(Node, row.node_id)
    if node is None:
        raise HTTPException(status_code=409, detail="Proxy Node no longer exists")
    path = f"/mtproto/tunnels/{row.node_proxy_id}"
    if payload.mode == "tunnel":
        if not payload.tunnel_id or not payload.forward_port:
            raise HTTPException(status_code=422, detail="tunnel_id and forward_port are required")
        tunnel = await db.get(MTProtoTunnel, payload.tunnel_id)
        if tunnel is None:
            raise HTTPException(status_code=404, detail="Tunnel not found")
        if payload.forward_port == tunnel.tunnel_port:
            raise HTTPException(status_code=422, detail="Forward port must differ from the tunnel port")
        taken = await db.scalar(select(AdminMTProtoProxy.id).where(
            AdminMTProtoProxy.tunnel_id == tunnel.id, AdminMTProtoProxy.forward_port == payload.forward_port,
            AdminMTProtoProxy.id != row.id))
        if taken:
            raise HTTPException(status_code=409, detail="Forward port is already used by another proxy")
        name = payload.forward_name or f"fwd-{payload.forward_port}"
        try:
            await mtproto_request(node, "PUT", path, {
                "remote_addr": f"{tunnel.host}:{tunnel.tunnel_port}", "token": tunnel.token, "pubkey": tunnel.pubkey,
                "service": name, "local_addr": f"127.0.0.1:{row.port}",
            })
        except Exception as exc:
            raise HTTPException(status_code=502, detail="Node did not accept the tunnel; nothing was changed") from exc
        if not row.tunnel_id:
            row.direct_host, row.direct_port = row.public_host, row.port
        row.tunnel_id, row.forward_port, row.forward_name, row.public_host = tunnel.id, payload.forward_port, name, tunnel.host
        action = "mtproto.connection.tunnel"
    else:
        if row.tunnel_id:
            try:
                await mtproto_request(node, "DELETE", path)
            except Exception as exc:
                raise HTTPException(status_code=502, detail="Node did not remove the tunnel; nothing was changed") from exc
            row.public_host = row.direct_host or row.public_host
            row.tunnel_id = row.forward_port = row.forward_name = row.direct_host = row.direct_port = None
        action = "mtproto.connection.direct"
    db.add(AdminAuditLog(
        admin_id=admin.id, admin_username=admin.username, action=action,
        resource_type="mtproto_proxy", resource_id=str(row.id), details={"tunnel_id": row.tunnel_id, "forward_port": row.forward_port},
        ip_address=(request.client.host if request.client else "Unknown"), success=True,
    ))
    await db.commit()
    invalidate_all_subscription_links()
    query = urlencode({"server": row.public_host, "port": effective_port(row), "secret": row.secret})
    return {"id": row.id, "connection": "tunnel" if row.tunnel_id else "direct", "public_host": row.public_host,
            "port": effective_port(row), "tg_uri": f"tg://proxy?{query}", "telegram_url": f"https://t.me/proxy?{query}"}


@router.put("/{proxy_id}/enabled")
async def set_my_mtproto_proxy_enabled(proxy_id: int, payload: OperatorMTProtoEnabled, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_access(admin)
    row = await _get_owned_proxy(db, proxy_id, admin)
    node = await db.get(Node, row.node_id)
    inbound = await mtproto_request(node, "GET", f"/mtproto/inbounds/{row.node_proxy_id}")
    clients = inbound.get("clients") or []
    if not clients: raise HTTPException(status_code=409, detail="Proxy client is missing on Node")
    client = clients[0]
    await mtproto_request(node, "PUT", f"/mtproto/inbounds/{row.node_proxy_id}/clients/{client['id']}/enabled", {"enabled": payload.enabled})
    row.enabled = payload.enabled
    await db.commit()
    invalidate_all_subscription_links() if admin.is_owner else invalidate_admin_subscription_links(row.admin_id)
    return {"id": row.id, "enabled": row.enabled}


@router.post("/{proxy_id}/reset-quota", status_code=status.HTTP_204_NO_CONTENT)
async def reset_my_mtproto_proxy_quota(proxy_id: int, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_access(admin)
    row = await _get_owned_proxy(db, proxy_id, admin)
    node = await db.get(Node, row.node_id)
    if node is None:
        raise HTTPException(status_code=409, detail="Proxy Node no longer exists")
    inbound = await mtproto_request(node, "GET", f"/mtproto/inbounds/{row.node_proxy_id}")
    clients = inbound.get("clients") or []
    if not clients:
        raise HTTPException(status_code=409, detail="Proxy client is missing on Node")
    await mtproto_request(node, "POST", f"/mtproto/inbounds/{row.node_proxy_id}/clients/{clients[0]['id']}/reset-quota", {})
    return None


@router.delete("/{proxy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_mtproto_proxy(proxy_id: int, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    await _check_access(admin)
    row = await _get_owned_proxy(db, proxy_id, admin)
    node = await db.get(Node, row.node_id)
    if node is not None:
        if row.tunnel_id:  # stop the rathole client too (best effort)
            try:
                await mtproto_request(node, "DELETE", f"/mtproto/tunnels/{row.node_proxy_id}")
            except Exception:
                pass
        await mtproto_request(node, "DELETE", f"/mtproto/inbounds/{row.node_proxy_id}")
    admin_id = row.admin_id
    await db.delete(row)
    await db.commit()
    invalidate_all_subscription_links() if admin.is_owner else invalidate_admin_subscription_links(admin_id)


@router.get("/public-defaults/config")
async def get_public_defaults(db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    if not admin.is_owner:
        raise HTTPException(status_code=403, detail="Only the Owner can view MTProto public defaults")
    srow = await db.scalar(select(Settings))
    general = (srow.general if srow else None) or {}
    return {
        "default_public_address": general.get("mtproto_default_public_address") or "",
        "node_overrides": general.get("mtproto_node_public_address") or {},
    }


@router.put("/public-defaults/config")
async def set_public_defaults(payload: dict, request: Request, db: AsyncSession = Depends(get_db), admin: AdminDetails = Depends(get_current)):
    """Owner sets the default domain/IP for representatives and optional per-Node overrides."""
    if not admin.is_owner:
        raise HTTPException(status_code=403, detail="Only the Owner can change MTProto public defaults")
    row = await db.scalar(select(Settings).with_for_update())
    if row is None:
        raise HTTPException(status_code=503, detail="Panel settings are not initialized")
    general = dict(row.general or {})
    default = str(payload.get("default_public_address") or "").strip()
    general["mtproto_default_public_address"] = _validate_public_address(default) if default else ""
    overrides: dict[str, str] = {}
    for node_id, addr in (payload.get("node_overrides") or {}).items():
        if not str(node_id).isdigit() or not str(addr or "").strip():
            continue
        if await db.get(Node, int(node_id)) is None:
            raise HTTPException(status_code=404, detail=f"Node {node_id} not found")
        overrides[str(int(node_id))] = _validate_public_address(str(addr))
    general["mtproto_node_public_address"] = overrides
    row.general = general
    flag_modified(row, "general")
    db.add(AdminAuditLog(admin_id=admin.id, admin_username=admin.username, action="mtproto.public_defaults.update",
                         resource_type="settings", resource_id="mtproto_public_defaults",
                         details={"default": general["mtproto_default_public_address"], "nodes": list(overrides)},
                         ip_address=(request.client.host if request.client else "Unknown"), success=True))
    await db.commit()
    return {"default_public_address": general["mtproto_default_public_address"], "node_overrides": overrides}
