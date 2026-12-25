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
    async with GetDB() as db:
        inbounds = {
            tag: float(value)
            for tag, value in (
                await db.execute(select(InboundCoefficient.inbound_tag, InboundCoefficient.usage_coefficient))
            ).all()
            if float(value) != 1.0
        }
    _cache.update(at=now, inbounds=inbounds)
    return inbounds


def reset_factor_cache() -> None:
    _cache["at"] = 0.0


def tag_remark(remark: str, factor: float) -> str:
    if factor == 1.0:
        return remark
    suffix = f"x{format_factor(factor)}"
    return remark if remark.rstrip().endswith(suffix) else f"{remark} {suffix}"
