from sqlalchemy import delete, select

from app import scheduler
from app.core.manager import core_manager
from app.db import GetDB
from app.db.crud.host import get_inbounds_not_in_tags, remove_inbounds
from app.db.models import InboundCoefficient
from app.subscription.factor import reset_factor_cache
from app.utils.logger import get_logger
from config import job_settings, runtime_settings

logger = get_logger("jobs")

# Coefficient rows whose inbound did not exist on the previous run. A row is purged only when
# it is orphaned on two consecutive runs, so a tag set in the editor before the config is
# saved is never deleted by a single unlucky tick.
_orphan_coefficients: set[str] = set()


async def _purge_orphan_coefficients(db, in_use_inbounds: list[str]) -> None:
    global _orphan_coefficients
    if not in_use_inbounds:  # cores not loaded: never purge on an empty live set
        _orphan_coefficients = set()
        return
    live = set(in_use_inbounds)
    tags = set((await db.execute(select(InboundCoefficient.inbound_tag))).scalars().all())
    orphans = tags - live
    stale = orphans & _orphan_coefficients
    _orphan_coefficients = orphans - stale
    if not stale:
        return
    await db.execute(delete(InboundCoefficient).where(InboundCoefficient.inbound_tag.in_(stale)))
    await db.commit()
    reset_factor_cache()
    for tag in sorted(stale):
        logger.info(f"coefficient of missing inbound {tag} removed.")


async def remove_old_inbounds():
    await core_manager._reload_from_cache()
    in_use_inbounds = await core_manager.get_inbounds()

    async with GetDB() as db:
        old_inbounds = await get_inbounds_not_in_tags(db, in_use_inbounds)

        await remove_inbounds(db, old_inbounds)

        for inbound in old_inbounds:
            logger.info(f"inbound {inbound.tag} removed.")

        await _purge_orphan_coefficients(db, in_use_inbounds)


if runtime_settings.role.runs_scheduler:
    scheduler.add_job(
        remove_old_inbounds,
        "interval",
        seconds=job_settings.remove_old_inbounds_interval,
        coalesce=True,
        max_instances=1,
        id="remove_old_inbounds",
        replace_existing=True,
    )
