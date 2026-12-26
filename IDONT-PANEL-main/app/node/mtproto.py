"""Authenticated Panel-to-Node client for the Node MTProto REST management API."""

from __future__ import annotations

import ssl
from typing import Any

import httpx
from fastapi import HTTPException

from app.db.models import Node


def _client(node: Node) -> httpx.AsyncClient:
    if not node.api_key:
        raise HTTPException(status_code=409, detail="Node API key is not configured")
    if not node.server_ca or "BEGIN CERTIFICATE" not in node.server_ca:
        raise HTTPException(status_code=409, detail="Node CA certificate is missing; refusing an insecure connection")
    try:
        context = ssl.create_default_context(cadata=node.server_ca)
    except (ssl.SSLError, ValueError) as exc:
        raise HTTPException(status_code=409, detail="Node CA certificate is invalid") from exc
    host = node.address
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    base_url = f"https://{host}:{node.api_port}"
    return httpx.AsyncClient(
        base_url=base_url,
        verify=context,
        timeout=httpx.Timeout(float(node.default_timeout or 10)),
        headers={"x-api-key": node.api_key},
    )


async def mtproto_request(node: Node, method: str, path: str, payload: dict | None = None) -> Any:
    async with _client(node) as client:
        try:
            response = await client.request(method, path, json=payload)
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=502, detail=f"Node MTProto API connection failed: {exc}") from exc
    if response.status_code >= 400:
        detail = response.text[:1000].strip()
        status = response.status_code
        # A Node 401/403 is about the Node API key, not the admin's session.
        if status in (401, 403):
            status, detail = 502, "Node rejected the API key; check the Node settings"
        elif status == 404 and detail == "404 page not found":
            status, detail = 502, "This Node is outdated; update it from the Panel or terminal"
        raise HTTPException(status_code=status, detail=detail or "Node MTProto API error")
    if response.status_code == 204 or not response.content:
        return None
    try:
        return response.json()
    except ValueError as exc:
        raise HTTPException(status_code=502, detail="Node returned invalid MTProto API JSON") from exc
