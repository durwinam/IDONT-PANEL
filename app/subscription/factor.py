"""Automatic "xN" tag for hosts whose traffic is billed with a multiplier.

The suffix is added when the subscription is rendered, after every per-admin or
Owner remark change, so a multiplied host can't be sold without showing it.
"""

import time

from sqlalchemy import select

from app.db import GetDB
from app.db.models import InboundCoefficient

_TTL = 15.0
_cache: dict = {"at": 0.0, "inbounds": {}, "hosts": {}}


def format_factor(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


async def load_factors() -> tuple[dict[str, float], dict[int, float]]:
    now = time.monotonic()
    if now - _cache["at"] < _TTL:
        return _cache["inbounds"], _cache["hosts"]
    async with GetDB() as db:
        inbounds = {
            tag: float(value)
            for tag, value in (
                await db.execute(select(InboundCoefficient.inbound_tag, InboundCoefficient.usage_coefficient))
            ).all()
            if float(value) != 1.0
        }
    hosts: dict[int, float] = {}  # host-level multipliers are no longer used
    _cache.update(at=now, inbounds=inbounds, hosts=hosts)
    return inbounds, hosts


def reset_factor_cache() -> None:
    _cache["at"] = 0.0


def host_factor(inbounds: dict[str, float], hosts: dict[int, float], inbound_tag: str | None, host_id: int | None) -> float:
    return inbounds.get(inbound_tag or "", 1.0) * hosts.get(host_id or 0, 1.0)


def tag_remark(remark: str, factor: float) -> str:
    if factor == 1.0:
        return remark
    suffix = f"x{format_factor(factor)}"
    return remark if remark.rstrip().endswith(suffix) else f"{remark} {suffix}"
