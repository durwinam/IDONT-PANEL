"""Cached inbound traffic coefficients used for subscription labels."""

import time

from sqlalchemy import select

from app.db import GetDB
from app.db.models import InboundCoefficient

_TTL = 15.0
_cache: dict = {"at": 0.0, "inbounds": {}}


def format_factor(value: float) -> str:
    return f"{value:.4f}".rstrip("0").rstrip(".")


async def load_factors() -> dict[str, float]:
    now = time.monotonic()
    if now - _cache["at"] < _TTL:
        return _cache["inbounds"]
    live = await live_inbound_tags()
    async with GetDB() as db:
        inbounds = {
            tag: float(value)
            for tag, value in (
                await db.execute(select(InboundCoefficient.inbound_tag, InboundCoefficient.usage_coefficient))
            ).all()
            if float(value) != 1.0 and (live is None or tag in live)
        }
    _cache.update(at=now, inbounds=inbounds)
    return inbounds


async def live_inbound_tags() -> set[str] | None:
    """Tags of inbounds that currently exist in the loaded cores.

    Returns None when they cannot be determined (cores not loaded yet), so that
    real coefficients are never hidden by a transient empty state.
    """
    try:
        from app.core.manager import core_manager

        tags = set(await core_manager.get_inbounds())
    except Exception:
        return None
    return tags or None


def reset_factor_cache() -> None:
    _cache["at"] = 0.0


def tag_remark(remark: str, factor: float) -> str:
    if factor == 1.0:
        return remark
    suffix = f"x{format_factor(factor)}"
    return remark if remark.rstrip().endswith(suffix) else f"{remark} {suffix}"
