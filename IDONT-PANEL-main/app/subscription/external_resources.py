"""Safe, bounded loading of admin-assigned external subscription resources."""
import asyncio
from datetime import UTC, datetime
import ipaddress
import socket
import time

from app.node.mtproto_endpoint import effective_port
from urllib.parse import quote, urlsplit, urlunsplit

import aiohttp
from sqlalchemy import select

from app.db.models import AdminMTProtoProxy, UserExternalResource

_MAX_BODY = 2 * 1024 * 1024
_CACHE_TTL = 60
_cache: dict[tuple[int, int], tuple[float, list[str]]] = {}
_cache_lock = asyncio.Lock()


class _PublicDNSResolver(aiohttp.abc.AbstractResolver):
    """Resolve once per connection and pin only globally routable addresses."""
    async def resolve(self, host, port=0, family=socket.AF_UNSPEC):
        loop = asyncio.get_running_loop()
        records = await loop.getaddrinfo(host, port, family=family, type=socket.SOCK_STREAM)
        resolved = []
        for record_family, _, proto, _, sockaddr in records:
            address = ipaddress.ip_address(sockaddr[0])
            if not address.is_global:
                raise OSError("External subscription host resolved to a non-public address")
            resolved.append({
                "hostname": host, "host": sockaddr[0], "port": port,
                "family": record_family, "proto": proto, "flags": 0,
            })
        if not resolved:
            raise OSError("External subscription host did not resolve")
        return resolved

    async def close(self):
        return None


async def _fetch_subscription(url: str) -> list[str]:
    parsed = urlsplit(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme != "https" or not host:
        raise ValueError("External subscriptions must use HTTPS")
    if host in {"localhost", "localhost.localdomain", "metadata.google.internal"} or host.endswith((".localhost", ".local", ".internal")):
        raise ValueError("Local and metadata hosts are not allowed")
    timeout = aiohttp.ClientTimeout(total=8, connect=3, sock_read=5)
    connector = aiohttp.TCPConnector(resolver=_PublicDNSResolver(), use_dns_cache=False, ssl=True, limit=2)
    async with aiohttp.ClientSession(timeout=timeout, connector=connector, trust_env=False) as session:
        async with session.get(url, allow_redirects=False, headers={"Accept": "text/plain, application/octet-stream"}) as response:
            if response.status != 200:
                raise ValueError(f"External subscription returned HTTP {response.status}")
            if response.content_length and response.content_length > _MAX_BODY:
                raise ValueError("External subscription exceeds the 2 MiB limit")
            body = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                body.extend(chunk)
                if len(body) > _MAX_BODY:
                    raise ValueError("External subscription exceeds the 2 MiB limit")
    text = bytes(body).decode("utf-8-sig", errors="replace")
    lines = []
    allowed = ("vless://", "vmess://", "trojan://", "ss://", "socks://", "http://", "https://", "hysteria2://", "tuic://", "wireguard://")
    candidates = text.splitlines()
    if candidates and not any(line.strip().lower().startswith(allowed) for line in candidates):
        import base64
        try:
            decoded = base64.b64decode("".join(text.split()), validate=True).decode("utf-8-sig", errors="strict")
            candidates = decoded.splitlines()
        except Exception:
            candidates = []
    for raw in candidates:
        line = raw.strip()
        if line.lower().startswith(allowed) and len(line) <= 8192:
            lines.append(line)
            if len(lines) >= 1000:
                break
    return lines


def invalidate_subscription_links(user_id: int) -> None:
    """Invalidate the short-lived per-user subscription resource cache."""
    for key in [key for key in _cache if key[1] == int(user_id)]:
        _cache.pop(key, None)


def invalidate_admin_subscription_links(admin_id: int) -> None:
    """Invalidate cached subscription output for every user owned by an admin."""
    for key in [key for key in _cache if key[0] == int(admin_id)]:
        _cache.pop(key, None)


def invalidate_all_subscription_links() -> None:
    """Invalidate cached outputs after an Owner changes cross-admin resources."""
    _cache.clear()


async def subscription_additional_links(db, user) -> list[str]:
    """Return enabled, user-owned external links and assigned MTProto proxies."""
    admin_id = getattr(user, "admin_id", None)
    user_id = getattr(user, "id", None)
    if not admin_id or not user_id:
        return []
    key = (int(admin_id), int(user_id))
    now = time.monotonic()
    async with _cache_lock:
        cached = _cache.get(key)
        if cached and cached[0] > now:
            return list(cached[1])
    rows = (await db.scalars(select(UserExternalResource).where(
        UserExternalResource.user_id == user_id,
        UserExternalResource.admin_id == admin_id,
        UserExternalResource.enabled.is_(True),
        (UserExternalResource.expires_at.is_(None) | (UserExternalResource.expires_at > datetime.now(UTC))),
    ).order_by(UserExternalResource.sort_order, UserExternalResource.id))).all()
    result: list[str] = []
    subscription_rows = []
    for row in rows:
        if row.resource_type == "share_link":
            if row.prefix:
                parsed = urlsplit(row.url)
                fragment = f"{row.prefix}-{parsed.fragment}" if parsed.fragment else row.prefix
                result.append(urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, fragment)))
            else:
                result.append(row.url)
        else:
            subscription_rows.append(row)
    if subscription_rows:
        # Fetch remote sources concurrently so one slow source cannot stall the page for N x 8s.
        fetched = await asyncio.gather(
            *(_fetch_subscription(row.url) for row in subscription_rows[:20]), return_exceptions=True
        )
        changed = False
        for row, outcome in zip(subscription_rows, fetched):
            if isinstance(outcome, BaseException):
                message = (str(outcome) or type(outcome).__name__)[:500]
                if row.last_error != message:
                    row.last_error = message
                    changed = True
                continue
            result.extend(outcome)
            if row.last_error:
                row.last_error = None
                changed = True
        if changed:
            try:
                await db.commit()
            except Exception:
                await db.rollback()
    selected_ids = list(dict.fromkeys(getattr(user, "mtproto_proxy_ids", None) or []))[:50]
    if selected_ids:
        proxy_query = select(AdminMTProtoProxy).where(
            AdminMTProtoProxy.id.in_(selected_ids),
            AdminMTProtoProxy.enabled.is_(True),
        )
        is_owner = bool(getattr(getattr(getattr(user, "admin", None), "role", None), "is_owner", False))
        if not is_owner:
            proxy_query = proxy_query.where(AdminMTProtoProxy.admin_id == admin_id)
        proxies = (await db.scalars(proxy_query)).all()
        for proxy in proxies:
            if proxy.expire_at is not None and proxy.expire_at.timestamp() <= time.time():
                continue
            if proxy.data_limit and proxy.data_limit <= 0:
                continue
            secret = quote(proxy.secret, safe="")
            result.append(f"https://t.me/proxy?server={quote(proxy.public_host, safe='')}&port={effective_port(proxy)}&secret={secret}")
    async with _cache_lock:
        _cache[key] = (now + _CACHE_TTL, result[:1500])
        if len(_cache) > 5000:
            for old_key, value in list(_cache.items()):
                if value[0] <= now:
                    _cache.pop(old_key, None)
    return list(result[:1500])
