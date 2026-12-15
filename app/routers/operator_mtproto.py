import asyncio
import random
import ipaddress
import re
from datetime import UTC, datetime, time as datetime_time

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.db import AsyncSession, get_db
from app.db.models import AdminMTProtoProxy, CoreConfig, Node, NodeStatus
from app.models.admin import AdminDetails
from app.node.mtproto import mtproto_request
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
            "public_host": row.public_host, "port": row.port, "secret": row.secret,
            "enabled": row.enabled, "data_limit": row.data_limit, "expire_at": row.expire_at,
            "used_bytes": 0, "connections": 0,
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
    node = await _select_node(db)
    public_host = node.address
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
        return {"id": row.id, "name": row.name, "public_host": row.public_host, "port": row.port, "secret": row.secret, "enabled": row.enabled, "node_id": row.node_id}
    except Exception:
        await db.rollback()
        try:
            await mtproto_request(node, "DELETE", f"/mtproto/inbounds/{inbound['id']}")
        except Exception:
            pass
        raise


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
        await mtproto_request(node, "DELETE", f"/mtproto/inbounds/{row.node_proxy_id}")
    admin_id = row.admin_id
    await db.delete(row)
    await db.commit()
    invalidate_all_subscription_links() if admin.is_owner else invalidate_admin_subscription_links(admin_id)
