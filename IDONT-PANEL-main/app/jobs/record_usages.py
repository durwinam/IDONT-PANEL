import asyncio
import base64
import random
import time
from collections import defaultdict
from datetime import UTC, datetime as dt, timedelta as td
from decimal import Decimal, ROUND_FLOOR
from operator import attrgetter

from PasarGuardNodeBridge import NodeAPIError, PasarGuardNode
from PasarGuardNodeBridge.common.service_pb2 import StatType
from sqlalchemy import BigInteger, DateTime, and_, bindparam, case, func, insert, or_, select, union_all, update
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.postgresql import ARRAY, insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import DatabaseError, DataError, IntegrityError, OperationalError
from sqlalchemy.sql.expression import Insert

from app import on_shutdown, scheduler
from app.db import GetDB
from app.db.base import engine
from app.db.models import (
    Admin, Node, NodeInboundCounterSnapshot, InboundCoefficient, NodeInboundPolicy, NodeInboundUsage, NodeOutboundUsage, NodeStatus, NodeUsage, NodeUserUsage, NodeUserUsageFraction, System, User,
)
from app.node import node_manager
from app.operation.admin_sync import enforce_admin_limits_now
from app.settings import general_settings
from app.utils.logger import get_logger
from config import job_settings, runtime_settings, usage_settings

logger = get_logger("record-usages")

# Hard-limit concurrency: Prevent DB lock storms
# Start with 2-4, adjust based on DB performance
JOB_SEM = asyncio.Semaphore(3)  # Max 3 concurrent DB write operations
API_SEM = asyncio.Semaphore(10)  # Max 10 concurrent node stats RPCs
USAGE_COEFFICIENT_TTL_S = 60.0
NODE_USER_USAGE_BATCH_SIZE_BY_DIALECT = {
    "mysql": 1_000,
    "sqlite": 400,
}
USER_TRAFFIC_UPDATE_BATCH_SIZE_BY_DIALECT = {
    "mysql": 500,
    "sqlite": 400,
}
USER_ADMIN_LOOKUP_BATCH_SIZE = 1_000
OUTBOUND_TAG_MAX_LENGTH = 256
_pending_user_usage_history: defaultdict[tuple[dt, int, int], int] = defaultdict(int)
_user_usage_history_lock = asyncio.Lock()
_user_usage_history_last_flush: float | None = None
# Failed flushes keep at most this many older 10-minute buckets (one hour) next to the current one
USER_USAGE_HISTORY_MAX_PENDING_BUCKETS = 6
ONLINE_AT_WRITE_INTERVAL = td(minutes=1)
DEADLOCK_MAX_RETRIES = 5

# Prevent overlapping usage jobs from stacking writes (and deadlocks) when
# node stats calls take longer than the scheduler interval.
_user_usage_running = False
_node_usage_running = False
_inbound_usage_running = False
_usage_coefficient_cache: dict[int, tuple[float, float]] = {}
_inbound_usage_coefficient_cache: dict[int, tuple[dict[str, float], float]] = {}


def _monotonic_now() -> float:
    """Return the process clock used to schedule history flushes."""
    return time.monotonic()


def _chunked(items: list, size: int):
    for index in range(0, len(items), size):
        yield items[index : index + size]


async def get_dialect() -> str:
    """Get the database dialect name. Cached after first call since the dialect never changes."""
    if _dialect_cache:
        return _dialect_cache[0]
    async with GetDB() as db:
        dialect = db.bind.dialect.name
    _dialect_cache.append(dialect)
    return dialect


# Simple one-element list used as a mutable cache container (set once, read many times)
_dialect_cache: list[str] = []


def build_node_user_usage_upsert(dialect: str, upsert_params: list[dict]):
    """
    Build UPSERT statement for NodeUserUsage based on database dialect.

    Args:
        dialect: Database dialect name ('postgresql', 'mysql', or 'sqlite')
        upsert_params: List of parameter dicts with keys: uid, node_id, created_at, value

    Returns:
        list: One SQL statement and its bound parameters.
    """
    if dialect == "postgresql":
        source = (
            func.unnest(
                bindparam("uids", type_=ARRAY(BigInteger())),
                bindparam("node_ids", type_=ARRAY(BigInteger())),
                bindparam("created_ats", type_=ARRAY(DateTime(timezone=True))),
                bindparam("traffic_values", type_=ARRAY(BigInteger())),
            )
            .table_valued("uid", "node_id", "created_at", "value")
            .render_derived(name="source")
        )

        select_stmt = (
            select(
                source.c.created_at,
                source.c.uid,
                source.c.node_id,
                func.sum(source.c.value).label("used_traffic"),
            )
            .select_from(source.join(User, User.id == source.c.uid).join(Node, Node.id == source.c.node_id))
            .group_by(source.c.created_at, source.c.uid, source.c.node_id)
        )

        stmt = pg_insert(NodeUserUsage).from_select(
            ["created_at", "user_id", "node_id", "used_traffic"],
            select_stmt,
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["created_at", "user_id", "node_id"],
            set_={"used_traffic": NodeUserUsage.used_traffic + stmt.excluded.used_traffic},
        )
        return [
            (
                stmt,
                {
                    "uids": [param["uid"] for param in upsert_params],
                    "node_ids": [param["node_id"] for param in upsert_params],
                    "created_ats": [param["created_at"] for param in upsert_params],
                    "traffic_values": [param["value"] for param in upsert_params],
                },
            )
        ]

    if dialect == "mysql":
        # One statement that asyncmy sends as a multi-row VALUES list; building a UNION of
        # one SELECT per row cost more CPU than the write itself. IGNORE turns the foreign key
        # error of a user or node deleted since the stats were read into a warning and skips
        # that row, as the users and nodes join does on the other dialects.
        stmt = (
            mysql_insert(NodeUserUsage)
            .values(
                created_at=bindparam("created_at"),
                user_id=bindparam("uid"),
                node_id=bindparam("node_id"),
                used_traffic=bindparam("value"),
            )
            .prefix_with("IGNORE")
        )
        stmt = stmt.on_duplicate_key_update(used_traffic=NodeUserUsage.used_traffic + stmt.inserted.used_traffic)
        return [(stmt, upsert_params)]

    select_parts = []
    stmt_params = {}
    for index, param in enumerate(upsert_params):
        uid_key = f"uid_{index}"
        node_id_key = f"node_id_{index}"
        created_at_key = f"created_at_{index}"
        value_key = f"value_{index}"
        select_parts.append(
            select(
                bindparam(uid_key).label("uid"),
                bindparam(node_id_key).label("node_id"),
                bindparam(created_at_key).label("created_at"),
                bindparam(value_key).label("value"),
            )
        )
        stmt_params[uid_key] = param["uid"]
        stmt_params[node_id_key] = param["node_id"]
        stmt_params[created_at_key] = param["created_at"]
        stmt_params[value_key] = param["value"]

    source = union_all(*select_parts).subquery("source")
    select_stmt = (
        select(
            source.c.created_at,
            source.c.uid,
            source.c.node_id,
            func.sum(source.c.value).label("used_traffic"),
        )
        .select_from(source.join(User, User.id == source.c.uid).join(Node, Node.id == source.c.node_id))
        .group_by(source.c.created_at, source.c.uid, source.c.node_id)
    )

    stmt = sqlite_insert(NodeUserUsage).from_select(
        ["created_at", "user_id", "node_id", "used_traffic"],
        select_stmt,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["created_at", "user_id", "node_id"],
        set_={"used_traffic": NodeUserUsage.used_traffic + stmt.excluded.used_traffic},
    )
    return [(stmt, stmt_params)]


def build_node_outbound_usage_upsert(dialect: str, upsert_params: list[dict]):
    """Build one executemany UPSERT that adds per-outbound deltas to their bucket rows."""
    values = {
        "node_id": bindparam("node_id"),
        "created_at": bindparam("created_at"),
        "outbound_tag": bindparam("tag"),
        "uplink": bindparam("up"),
        "downlink": bindparam("down"),
    }
    if dialect == "mysql":
        # IGNORE skips a row whose node was deleted after the existing-node check
        stmt = mysql_insert(NodeOutboundUsage).values(**values).prefix_with("IGNORE")
        stmt = stmt.on_duplicate_key_update(
            uplink=NodeOutboundUsage.uplink + stmt.inserted.uplink,
            downlink=NodeOutboundUsage.downlink + stmt.inserted.downlink,
        )
        return [(stmt, upsert_params)]

    insert_fn = pg_insert if dialect == "postgresql" else sqlite_insert
    stmt = insert_fn(NodeOutboundUsage).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=["created_at", "node_id", "outbound_tag"],
        set_={
            "uplink": NodeOutboundUsage.uplink + stmt.excluded.uplink,
            "downlink": NodeOutboundUsage.downlink + stmt.excluded.downlink,
        },
    )
    return [(stmt, upsert_params)]


def build_user_traffic_update(dialect: str, usage_params: list[dict]):
    """Build a set-based user traffic update on PostgreSQL and MySQL, an executemany one on SQLite."""
    if dialect in ("postgresql", "mysql"):
        aggregated_usage = defaultdict(int)
        for param in usage_params:
            aggregated_usage[param["uid"]] += param["value"]

        aggregated_usage = dict(sorted(aggregated_usage.items()))

    if dialect == "mysql":
        # asyncmy runs an executemany UPDATE as one round trip per row, so add the
        # deltas of the whole batch in one statement with a CASE on the primary key
        stmt = (
            update(User)
            .where(User.id.in_(list(aggregated_usage)))
            .values(used_traffic=User.used_traffic + case(aggregated_usage, value=User.id))
            .execution_options(synchronize_session=False)
        )
        return stmt, None

    if dialect == "postgresql":
        source = (
            func.unnest(
                bindparam("uids", type_=ARRAY(BigInteger())),
                bindparam("traffic_values", type_=ARRAY(BigInteger())),
            )
            .table_valued("uid", "value")
            .render_derived(name="usage_source")
        )
        stmt = (
            update(User)
            .where(User.id == source.c.uid)
            .values(used_traffic=User.used_traffic + source.c.value)
            .execution_options(synchronize_session=False)
        )
        return (
            stmt,
            {
                "uids": list(aggregated_usage),
                "traffic_values": list(aggregated_usage.values()),
            },
        )

    stmt = (
        update(User)
        .where(User.id == bindparam("uid"))
        .values(used_traffic=User.used_traffic + bindparam("value"))
        .execution_options(synchronize_session=False)
    )
    return stmt, usage_params


def build_online_at_updates(dialect: str, user_ids: list[int], now: dt):
    """Build throttled online timestamp updates without per-user statements."""
    if not user_ids:
        return []

    cutoff = now - ONLINE_AT_WRITE_INTERVAL
    stale_online_at = or_(User.online_at.is_(None), User.online_at <= cutoff)

    if dialect == "postgresql":
        source = (
            func.unnest(bindparam("online_user_ids", type_=ARRAY(BigInteger())))
            .table_valued("uid")
            .render_derived(name="online_users")
        )
        stmt = (
            update(User)
            .where(User.id == source.c.uid, stale_online_at)
            .values(online_at=now)
            .execution_options(synchronize_session=False)
        )
        return [(stmt, {"online_user_ids": user_ids})]

    batch_size = NODE_USER_USAGE_BATCH_SIZE_BY_DIALECT.get(dialect, len(user_ids))
    return [
        (
            update(User)
            .where(User.id.in_(batch), stale_online_at)
            .values(online_at=now)
            .execution_options(synchronize_session=False),
            None,
        )
        for batch in _chunked(user_ids, batch_size)
    ]


async def update_users_traffic(usage_params: list[dict]) -> None:
    if not usage_params:
        return

    dialect = await get_dialect()
    ordered_params = sorted(usage_params, key=lambda item: int(item["uid"]))
    async with JOB_SEM:
        if dialect == "postgresql":
            await safe_execute(*build_user_traffic_update(dialect, ordered_params))
            return

        batch_size = USER_TRAFFIC_UPDATE_BATCH_SIZE_BY_DIALECT.get(dialect, len(ordered_params))
        for batch in _chunked(ordered_params, batch_size):
            await safe_execute(*build_user_traffic_update(dialect, batch))


async def touch_users_online_at(user_ids: list[int], now: dt | None = None) -> None:
    if not user_ids:
        return

    now = now or dt.now(UTC)
    dialect = await get_dialect()
    user_ids = sorted(set(user_ids))
    async with JOB_SEM:
        for stmt, params in build_online_at_updates(dialect, user_ids, now):
            await safe_execute(stmt, params)


def build_node_usage_upsert(dialect: str, upsert_param: dict):
    """
    Build UPSERT statement for NodeUsage based on database dialect.

    Args:
        dialect: Database dialect name ('postgresql', 'mysql', or 'sqlite')
        upsert_param: Parameter dict with keys: node_id, created_at, up, down

    Returns:
        tuple: (statements_list, params_list) - For SQLite returns 2 statements, others return 1
    """
    if dialect == "postgresql":
        stmt = pg_insert(NodeUsage).values(
            node_id=bindparam("node_id"),
            created_at=bindparam("created_at"),
            uplink=bindparam("up"),
            downlink=bindparam("down"),
        )
        stmt = stmt.on_conflict_do_update(
            index_elements=["created_at", "node_id"],
            set_={
                "uplink": NodeUsage.uplink + bindparam("up"),
                "downlink": NodeUsage.downlink + bindparam("down"),
            },
        )
        return [(stmt, [upsert_param])]

    elif dialect == "mysql":
        stmt = mysql_insert(NodeUsage).values(
            node_id=bindparam("node_id"),
            created_at=bindparam("created_at"),
            uplink=bindparam("up"),
            downlink=bindparam("down"),
        )
        stmt = stmt.on_duplicate_key_update(
            uplink=NodeUsage.uplink + stmt.inserted.uplink,
            downlink=NodeUsage.downlink + stmt.inserted.downlink,
        )
        return [(stmt, [upsert_param])]

    else:  # SQLite
        # Insert with OR IGNORE
        insert_stmt = (
            insert(NodeUsage)
            .values(
                node_id=bindparam("node_id"),
                created_at=bindparam("created_at"),
                uplink=0,
                downlink=0,
            )
            .prefix_with("OR IGNORE")
        )

        # Update with renamed bindparams to avoid conflicts
        update_stmt = (
            update(NodeUsage)
            .values(
                uplink=NodeUsage.uplink + bindparam("up"),
                downlink=NodeUsage.downlink + bindparam("down"),
            )
            .where(
                and_(
                    NodeUsage.node_id == bindparam("b_node_id"),
                    NodeUsage.created_at == bindparam("b_created_at"),
                )
            )
        )

        # Remap params for update statement
        update_param = {
            "up": upsert_param["up"],
            "down": upsert_param["down"],
            "b_node_id": upsert_param["node_id"],
            "b_created_at": upsert_param["created_at"],
        }

        return [(insert_stmt, [upsert_param]), (update_stmt, [update_param])]


def _mysql_errno(err) -> int | None:
    orig = getattr(err, "orig", err)
    args = getattr(orig, "args", None)
    if args and isinstance(args[0], int):
        return args[0]
    return None


def _is_retriable_db_error(err) -> bool:
    errno = _mysql_errno(err)
    if errno in (1213, 1205):
        return True
    orig = getattr(err, "orig", err)
    if getattr(orig, "code", None) == "40P01":
        return True
    message = str(err).lower()
    return "deadlock" in message or "lock wait timeout" in message or "database is locked" in message


async def safe_execute(stmt, params=None, max_retries: int = DEADLOCK_MAX_RETRIES):
    """
    Safely execute database operations with deadlock and connection handling.
    Creates a fresh DB session for each retry attempt to release locks.

    Args:
        stmt: SQLAlchemy statement to execute
        params (list[dict], optional): Parameters for the statement
        max_retries (int, optional): Maximum number of attempts including the first
    """
    statement = stmt

    # Get dialect once before retry loop to avoid repeated DB calls
    dialect = await get_dialect()
    if (
        dialect == "mysql"
        and isinstance(stmt, Insert)
        and (not hasattr(stmt, "_post_values_clause") or stmt._post_values_clause is None)
    ):
        # MySQL-specific IGNORE prefix - but skip if using ON DUPLICATE KEY UPDATE
        statement = stmt.prefix_with("IGNORE")

    connectable = engine
    if dialect == "mysql" and hasattr(engine, "execution_options"):
        # READ COMMITTED avoids gap/next-key locks that amplify MySQL deadlocks
        # during concurrent usage updates and upserts.
        connectable = engine.execution_options(isolation_level="READ COMMITTED")

    for attempt in range(max_retries):
        try:
            # engine.begin() ensures commit/rollback + connection return on exit
            async with connectable.begin() as conn:
                if params is None:
                    await conn.execute(statement)
                else:
                    await conn.execute(statement, params)
                return

        except (OperationalError, DatabaseError) as err:
            # Session auto-closed by context manager, locks released
            mysql_errno = _mysql_errno(err)
            is_sqlite_locked = "database is locked" in str(err).lower()

            if attempt < max_retries - 1 and _is_retriable_db_error(err):
                if is_sqlite_locked and attempt > 0:
                    # When SQLite is overloaded, extra retries become a self-DDOS
                    logger.warning("SQLite lock persisted after retry; dropping operation to prevent retry storm")
                    raise

                # Exponential backoff with jitter. Lock-wait timeouts get a longer base delay.
                base_delay = 0.2 * (2**attempt) if mysql_errno == 1205 else 0.1 * (2**attempt)
                jitter = random.uniform(0, base_delay * 0.5)
                logger.warning(
                    "Retrying usage write after %s (attempt %s/%s)",
                    f"MySQL {mysql_errno}" if mysql_errno else err.__class__.__name__,
                    attempt + 1,
                    max_retries,
                )
                await asyncio.sleep(base_delay + jitter)
                continue

            if attempt >= max_retries - 1 and _is_retriable_db_error(err):
                logger.error("Usage write failed after %s attempts: %s", max_retries, err)
            raise


def _get_time_bucket(now: dt | None = None) -> dt:
    """
    Get 10-minute time bucket instead of hourly to reduce hot row contention.
    This reduces lock contention by 6x (60 minutes / 10 minutes = 6).

    Args:
        now: Optional datetime to use (defaults to current time)

    Returns:
        datetime rounded down to 10-minute bucket
    """
    if now is None:
        now = dt.now(UTC)
    # Round down to 10-minute bucket: minute // 10 * 10
    return now.replace(minute=(now.minute // 10) * 10, second=0, microsecond=0)


def _prepare_node_user_usage_params(
    all_node_params: dict,
    usage_coefficients: dict,
    created_at: dt,
) -> list[dict]:
    """Normalize and aggregate nonzero node-user history deltas."""
    aggregated_params: defaultdict[tuple[int, int], int] = defaultdict(int)
    for node_id, params in all_node_params.items():
        if not params:
            continue
        coeff = usage_coefficients.get(node_id, 1.0)
        for p in params:
            effective_coeff = 1.0 if p.get("_pg_coefficient_applied") else coeff
            value = int(p["value"] * effective_coeff)
            if value:
                aggregated_params[(int(p["uid"]), node_id)] += value

    return [
        {
            "uid": uid,
            "value": value,
            "node_id": node_id,
            "created_at": created_at,
        }
        for (uid, node_id), value in aggregated_params.items()
        if value
    ]


async def _write_node_user_usage_params(dialect: str, upsert_params: list[dict]) -> None:
    """Write prepared history deltas using the existing dialect-specific UPSERTs."""
    if not upsert_params:
        return

    # Consistent lock order reduces InnoDB deadlocks across overlapping writers
    upsert_params.sort(key=lambda item: (item["uid"], item["node_id"]))

    batch_size = NODE_USER_USAGE_BATCH_SIZE_BY_DIALECT.get(dialect, len(upsert_params))
    batches = list(_chunked(upsert_params, batch_size))
    if len(batches) > 1:
        logger.debug(
            "Splitting %s node user usage rows into %s %s batches",
            len(upsert_params),
            len(batches),
            dialect,
        )

    # Execute batched UPSERTs with concurrency control
    async with JOB_SEM:
        for batch in batches:
            queries = build_node_user_usage_upsert(dialect, batch)
            try:
                for stmt, stmt_params in queries:
                    await safe_execute(stmt, stmt_params)
            except (DataError, IntegrityError) as err:
                # The same rows would be rejected again on every retry and block all later history writes
                logger.error(
                    "Dropped %s node user usage history rows (%s bytes) rejected by the database: %s",
                    len(batch),
                    sum(param["value"] for param in batch),
                    getattr(err, "orig", err),
                )


async def record_user_stats_batched(all_node_params: dict, usage_coefficients: dict):
    """Record node-user history immediately using batched dialect-specific UPSERTs."""
    if not all_node_params:
        return

    created_at = _get_time_bucket()
    dialect = await get_dialect()
    upsert_params = _prepare_node_user_usage_params(all_node_params, usage_coefficients, created_at)
    await _write_node_user_usage_params(dialect, upsert_params)


def _drop_stale_pending_user_usage_history() -> None:
    """Keep failed flushes from piling up history without limit."""
    buckets = sorted({created_at for created_at, _, _ in _pending_user_usage_history})
    if len(buckets) <= USER_USAGE_HISTORY_MAX_PENDING_BUCKETS:
        return
    cutoff = buckets[-USER_USAGE_HISTORY_MAX_PENDING_BUCKETS]
    stale_keys = [key for key in _pending_user_usage_history if key[0] < cutoff]
    for key in stale_keys:
        del _pending_user_usage_history[key]
    logger.error(
        "Dropped %s buffered node user usage history rows older than %s after repeated flush failures",
        len(stale_keys),
        cutoff.isoformat(),
    )


async def _flush_pending_user_usage_history_locked(now_monotonic: float | None = None) -> int:
    """Flush PostgreSQL history while the caller holds the history buffer lock."""
    global _user_usage_history_last_flush

    if not _pending_user_usage_history:
        return 0

    upsert_params = [
        {
            "uid": uid,
            "value": value,
            "node_id": node_id,
            "created_at": created_at,
        }
        for (created_at, uid, node_id), value in _pending_user_usage_history.items()
        if value
    ]
    if upsert_params:
        try:
            await _write_node_user_usage_params("postgresql", upsert_params)
        except Exception:
            _drop_stale_pending_user_usage_history()
            raise
    _pending_user_usage_history.clear()
    _user_usage_history_last_flush = now_monotonic if now_monotonic is not None else _monotonic_now()
    return len(upsert_params)


async def flush_user_usage_history_if_due(now_monotonic: float | None = None) -> int:
    """Flush buffered PostgreSQL history once its configured deadline passes."""
    global _user_usage_history_last_flush

    if not _pending_user_usage_history:
        return 0

    now_monotonic = now_monotonic if now_monotonic is not None else _monotonic_now()
    async with _user_usage_history_lock:
        if _user_usage_history_last_flush is None:
            _user_usage_history_last_flush = now_monotonic
            return 0
        flush_due = now_monotonic - _user_usage_history_last_flush >= usage_settings.user_usage_history_flush_interval
        if not flush_due:
            return 0
        return await _flush_pending_user_usage_history_locked(now_monotonic)


async def record_user_stats(all_node_params: dict, usage_coefficients: dict) -> None:
    """Coalesce PostgreSQL history writes while preserving immediate fallback paths."""
    if not all_node_params:
        return

    dialect = await get_dialect()
    if dialect != "postgresql":
        await record_user_stats_batched(all_node_params, usage_coefficients)
        return

    created_at = _get_time_bucket()
    upsert_params = _prepare_node_user_usage_params(all_node_params, usage_coefficients, created_at)
    if not upsert_params:
        return

    now_monotonic = _monotonic_now()
    async with _user_usage_history_lock:
        bucket_changed = any(key[0] != created_at for key in _pending_user_usage_history)
        if bucket_changed:
            try:
                flushed_rows = await _flush_pending_user_usage_history_locked(now_monotonic)
                logger.debug("Flushed %s node user usage history rows before bucket rollover", flushed_rows)
            except Exception:
                for param in upsert_params:
                    key = (param["created_at"], param["uid"], param["node_id"])
                    _pending_user_usage_history[key] += param["value"]
                raise

        for param in upsert_params:
            key = (param["created_at"], param["uid"], param["node_id"])
            _pending_user_usage_history[key] += param["value"]

        if _user_usage_history_last_flush is None:
            # Preserve the established contract that the first sample is
            # immediately queryable. Later samples are coalesced until the
            # configured interval or bucket rollover.
            flushed_rows = await _flush_pending_user_usage_history_locked(now_monotonic)
            logger.debug("Flushed %s initial node user usage history rows", flushed_rows)
            return
        flush_due = now_monotonic - _user_usage_history_last_flush >= usage_settings.user_usage_history_flush_interval
        if flush_due:
            flushed_rows = await _flush_pending_user_usage_history_locked(now_monotonic)
            logger.debug("Flushed %s coalesced node user usage history rows", flushed_rows)


@on_shutdown
async def _flush_user_usage_history_on_shutdown() -> None:
    """Best-effort flush of PostgreSQL analytical history during graceful shutdown."""
    async with _user_usage_history_lock:
        if not _pending_user_usage_history:
            return
        try:
            flushed_rows = await _flush_pending_user_usage_history_locked()
            logger.info("Flushed %s pending node user usage history rows on shutdown", flushed_rows)
        except Exception:
            logger.exception("Failed to flush pending node user usage history during shutdown")


async def record_node_stats_batched(all_node_params: dict, created_at: dt | None = None):
    """
    Record node-level statistics for ALL nodes in batched operations.
    This reduces write amplification and lock contention.

    Args:
        all_node_params: Dict mapping node_id -> list of node stat params
        created_at: Bucket to write into; defaults to the current one
    """
    if not all_node_params:
        return

    created_at = created_at or _get_time_bucket()
    dialect = await get_dialect()

    # Process each node's stats with concurrency control
    async def _record_single_node(node_id: int, params: list[dict]):
        if not params:
            return

        # Aggregate uplink and downlink from params
        total_up = sum(p.get("up", 0) for p in params)
        total_down = sum(p.get("down", 0) for p in params)

        if not (total_up or total_down):
            return

        upsert_param = {
            "node_id": node_id,
            "created_at": created_at,
            "up": total_up,
            "down": total_down,
        }

        # Execute with concurrency control
        async with JOB_SEM:
            queries = build_node_usage_upsert(dialect, upsert_param)
            for stmt, stmt_params in queries:
                await safe_execute(stmt, stmt_params)

    # Execute all node stats with limited concurrency
    tasks = [_record_single_node(node_id, params) for node_id, params in all_node_params.items()]
    if tasks:
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for node_id, result in zip(all_node_params, results):
            if isinstance(result, Exception):
                logger.error("Failed to record node usage history for node %s: %s", node_id, result)


def _prepare_node_outbound_usage_params(all_node_params: dict, created_at: dt) -> list[dict]:
    """Fold outbound deltas into one nonzero row per node and tag."""
    aggregated: dict[tuple[int, str], list[int]] = {}
    for node_id, params in all_node_params.items():
        for param in params or ():
            tag = (param.get("tag") or "")[:OUTBOUND_TAG_MAX_LENGTH]
            if not tag:
                continue
            totals = aggregated.setdefault((node_id, tag), [0, 0])
            totals[0] += param.get("up", 0)
            totals[1] += param.get("down", 0)

    return [
        {"node_id": node_id, "tag": tag, "up": up, "down": down, "created_at": created_at}
        for (node_id, tag), (up, down) in sorted(aggregated.items())
        if up or down
    ]


async def record_outbound_stats_batched(all_node_params: dict, created_at: dt | None = None) -> None:
    """Record per-outbound history for nodes that still exist."""
    upsert_params = _prepare_node_outbound_usage_params(all_node_params, created_at or _get_time_bucket())
    if not upsert_params:
        return

    # A node deleted since its stats were read would fail the whole batch on its foreign key
    async with GetDB() as db:
        existing_ids = set(
            (
                await db.execute(select(Node.id).where(Node.id.in_({param["node_id"] for param in upsert_params})))
            ).scalars()
        )
    upsert_params = [param for param in upsert_params if param["node_id"] in existing_ids]
    if not upsert_params:
        return

    dialect = await get_dialect()
    async with JOB_SEM:
        try:
            for stmt, stmt_params in build_node_outbound_usage_upsert(dialect, upsert_params):
                await safe_execute(stmt, stmt_params)
        except (DataError, IntegrityError) as err:
            logger.error(
                "Dropped %s node outbound usage rows rejected by the database: %s",
                len(upsert_params),
                getattr(err, "orig", err),
            )


def _counter_delta(current: int, previous: int | None) -> int:
    """Return a non-negative delta, treating a decreased cumulative counter as a reset."""
    current = max(0, int(current or 0))
    if previous is None or current < previous:
        return current
    return current - previous


def _process_inbounds_stats_response(stats_response) -> dict[str, dict[str, int]]:
    """Normalize cumulative inbound counters without resetting Xray's counters."""
    counters: dict[str, dict[str, int]] = defaultdict(lambda: {"up": 0, "down": 0})
    for stat in getattr(stats_response, "stats", ()):
        tag = (getattr(stat, "name", "") or "")[:OUTBOUND_TAG_MAX_LENGTH]
        value = max(0, int(getattr(stat, "value", 0) or 0))
        stat_type = getattr(stat, "type", "")
        if not tag or not value:
            continue
        if stat_type == "uplink":
            counters[tag]["up"] = value
        elif stat_type == "downlink":
            counters[tag]["down"] = value
    return dict(counters)


async def get_inbounds_stats(node: PasarGuardNode, node_id: int) -> tuple[dt, dict[str, dict[str, int]]] | None:
    """Read cumulative inbound counters and retain the sample time for stale-read protection.

    reset=False is intentional and required; the collector must never clear Xray's counters.
    """
    try:
        observed_at = dt.now(UTC)
        response = await node.get_stats(stat_type=StatType.Inbounds, reset=False, timeout=15)
        return observed_at, _process_inbounds_stats_response(response)
    except NodeAPIError as exc:
        logger.error("Failed to get inbound stats from node %s: %s", node_id, exc.detail)
    except Exception:
        logger.exception("Failed to get inbound stats from node %s", node_id)
    return None


async def _apply_pending_inbound_policy_node(node_id: int) -> bool:
    """Re-apply a node's current core config after an inbound policy transition."""
    from app.db.crud.node import get_node_by_id
    from app.operation import OperatorType
    from app.operation.node import NodeOperation

    try:
        async with GetDB() as db:
            node = await get_node_by_id(db, node_id, load_usage_logs=False)
            if node is None or node.status in (NodeStatus.disabled, NodeStatus.limited):
                return False
            await NodeOperation(OperatorType.API).connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
            await db.refresh(node)
            if node.status == NodeStatus.connected:
                await db.execute(
                    update(NodeInboundPolicy)
                    .where(NodeInboundPolicy.node_id == node_id, NodeInboundPolicy.sync_pending.is_(True))
                    .values(sync_pending=False)
                )
                await db.commit()
                return True
    except Exception:
        logger.exception("Failed to apply pending inbound policies for node %s", node_id)
    return False


async def apply_pending_inbound_limits() -> None:
    """Push a changed panel-wide inbound cap to every connected node; retried until all succeed."""
    async with GetDB() as db:
        pending = list((await db.execute(
            select(InboundCoefficient.id).where(InboundCoefficient.sync_pending.is_(True))
        )).scalars().all())
        if not pending:
            return
        node_ids = list((await db.execute(select(Node.id).where(Node.status == NodeStatus.connected))).scalars().all())
    results = [await _apply_pending_inbound_policy_node(node_id) for node_id in node_ids]
    if all(results):
        async with GetDB() as db:
            await db.execute(update(InboundCoefficient).where(InboundCoefficient.id.in_(pending)).values(sync_pending=False))
            await db.commit()


async def reconcile_pending_inbound_policies() -> None:
    await apply_pending_inbound_limits()
    async with GetDB() as db:
        result = await db.execute(
            select(NodeInboundPolicy.node_id).where(NodeInboundPolicy.sync_pending.is_(True)).distinct()
        )
        node_ids = list(result.scalars().all())
    for node_id in node_ids:
        await _apply_pending_inbound_policy_node(node_id)


def _calculate_inbound_quota_state(
    *, used_bytes: int, raw_delta_bytes: int, quota_bytes: int | None, already_reached: bool
) -> tuple[int, bool, bool]:
    """Advance a real-byte inbound quota counter and report a new threshold crossing."""
    next_used = min(
        max(0, int(used_bytes)) + max(0, int(raw_delta_bytes)),
        9_223_372_036_854_775_807,
    )
    reached = bool(quota_bytes is not None and quota_bytes > 0 and next_used >= quota_bytes)
    transition = bool(reached and not already_reached)
    return next_used, bool(already_reached or reached), transition


async def _store_inbound_counter_deltas(
    node_id: int, counters: dict[str, dict[str, int]], observed_at: dt | None = None
) -> bool:
    """Atomically convert cumulative counters into deltas and persist snapshots + history.

    Counter decreases are treated as an Xray restart/reset: the new counter value is
    counted as the post-restart delta. This avoids negative traffic and preserves
    all traffic observable between successful polls without resetting Xray stats.
    """
    if not counters:
        return False
    quota_transition = False
    dialect = await get_dialect()
    now = observed_at or dt.now(UTC)
    bucket = _get_time_bucket(now)
    insert_fn = mysql_insert if dialect == "mysql" else (pg_insert if dialect == "postgresql" else sqlite_insert)

    async with engine.begin() as conn:
        for tag, current in counters.items():
            # Seed the first snapshot with the current counters, not historical traffic.
            # The subsequent row lock also serializes first-observation races.
            seed_stmt = insert_fn(NodeInboundCounterSnapshot).values(
                node_id=node_id, inbound_tag=tag, uplink=current["up"], downlink=current["down"], updated_at=now
            )
            if dialect == "mysql":
                seed_stmt = seed_stmt.on_duplicate_key_update(inbound_tag=seed_stmt.inserted.inbound_tag)
            else:
                seed_stmt = seed_stmt.on_conflict_do_nothing(index_elements=["node_id", "inbound_tag"])
            await conn.execute(seed_stmt)

            previous = (
                await conn.execute(
                    select(
                        NodeInboundCounterSnapshot.id,
                        NodeInboundCounterSnapshot.uplink,
                        NodeInboundCounterSnapshot.downlink,
                        NodeInboundCounterSnapshot.updated_at,
                    )
                    .where(
                        NodeInboundCounterSnapshot.node_id == node_id,
                        NodeInboundCounterSnapshot.inbound_tag == tag,
                    )
                    .with_for_update()
                )
            ).one()
            snapshot_id, previous_up, previous_down, previous_observed_at = previous

            # SQLite and MySQL may return timezone-naive DATETIME values; stored
            # timestamps are UTC, so normalize before comparing with the aware sample.
            if previous_observed_at is not None and previous_observed_at.tzinfo is None:
                previous_observed_at = previous_observed_at.replace(tzinfo=UTC)

            # A slower RPC may finish after a newer sample was already committed.
            # Never interpret that older value as a counter reset.
            if previous_observed_at is not None and previous_observed_at >= now:
                continue

            up_delta = _counter_delta(current["up"], previous_up)
            down_delta = _counter_delta(current["down"], previous_down)

            # Compare-and-swap is required in addition to row locks: SQLite
            # ignores SELECT .. FOR UPDATE, and multiple Panel workers may poll
            # the same Node concurrently. Only the worker that still sees the
            # exact snapshot it read may advance it and write the corresponding
            # delta; all competing samples are retried by the next scheduler tick.
            snapshot_update = await conn.execute(
                update(NodeInboundCounterSnapshot)
                .where(
                    NodeInboundCounterSnapshot.id == snapshot_id,
                    NodeInboundCounterSnapshot.uplink == previous_up,
                    NodeInboundCounterSnapshot.downlink == previous_down,
                    NodeInboundCounterSnapshot.updated_at == previous_observed_at,
                )
                .values(uplink=current["up"], downlink=current["down"], updated_at=now)
            )
            if snapshot_update.rowcount != 1:
                continue

            if not (up_delta or down_delta):
                continue
            history_values = {
                "created_at": bucket, "node_id": node_id, "inbound_tag": tag,
                "uplink": up_delta, "downlink": down_delta,
            }
            history_stmt = insert_fn(NodeInboundUsage).values(**history_values)
            if dialect == "mysql":
                history_stmt = history_stmt.on_duplicate_key_update(
                    uplink=NodeInboundUsage.uplink + history_stmt.inserted.uplink,
                    downlink=NodeInboundUsage.downlink + history_stmt.inserted.downlink,
                )
            else:
                history_stmt = history_stmt.on_conflict_do_update(
                    index_elements=["created_at", "node_id", "inbound_tag"],
                    set_={
                        "uplink": NodeInboundUsage.uplink + history_stmt.excluded.uplink,
                        "downlink": NodeInboundUsage.downlink + history_stmt.excluded.downlink,
                    },
                )
            await conn.execute(history_stmt)

            total_delta = up_delta + down_delta
            if total_delta > 0:
                # Panel-wide cap: real bytes summed over every node.
                await conn.execute(
                    update(InboundCoefficient)
                    .where(InboundCoefficient.inbound_tag == tag)
                    .values(used_bytes=InboundCoefficient.used_bytes + total_delta)
                )
                crossed = await conn.execute(
                    update(InboundCoefficient)
                    .where(
                        InboundCoefficient.inbound_tag == tag,
                        InboundCoefficient.data_limit > 0,
                        InboundCoefficient.used_bytes >= InboundCoefficient.data_limit,
                        InboundCoefficient.limit_reached.is_(False),
                    )
                    .values(limit_reached=True, sync_pending=True)
                )
                quota_transition = quota_transition or crossed.rowcount == 1
                policy_result = await conn.execute(
                    select(
                        NodeInboundPolicy.id,
                        NodeInboundPolicy.used_bytes,
                        NodeInboundPolicy.quota_bytes,
                        NodeInboundPolicy.quota_reached,
                        NodeInboundPolicy.enabled,
                        NodeInboundPolicy.sync_pending,
                    )
                    .where(
                        NodeInboundPolicy.node_id == node_id,
                        NodeInboundPolicy.inbound_tag == tag,
                    )
                    .with_for_update()
                )
                policy = policy_result.first()
                if policy is not None:
                    policy_id, used_bytes, quota_bytes, quota_reached, enabled, sync_pending = policy
                    # Inbound quota is a hard cap on real bytes transferred by this
                    # inbound. Billing coefficients are applied separately to user
                    # usage and must never inflate or shrink the real-byte quota.
                    next_used, reached_state, reached_now = _calculate_inbound_quota_state(
                        used_bytes=int(used_bytes or 0),
                        raw_delta_bytes=int(total_delta),
                        quota_bytes=quota_bytes,
                        already_reached=bool(quota_reached),
                    )
                    await conn.execute(
                        update(NodeInboundPolicy)
                        .where(NodeInboundPolicy.id == policy_id)
                        .values(
                            used_bytes=next_used,
                            usage_fraction=0.0,
                            quota_reached=reached_state,
                            sync_pending=bool(sync_pending or reached_now),
                            updated_at=now,
                        )
                    )
                    quota_transition = quota_transition or bool(reached_now and enabled)
    return quota_transition


async def record_inbound_usages() -> None:
    """Collect per-inbound cumulative counters on a single non-overlapping job."""
    global _inbound_usage_running
    if _inbound_usage_running:
        logger.warning("record_inbound_usages skipped; previous run is still in progress")
        return
    _inbound_usage_running = True
    try:
        nodes = await node_manager.get_healthy_nodes()
        if not nodes:
            return
        results = await asyncio.gather(
            *[_bounded_node_rpc(get_inbounds_stats(node, node_id)) for node_id, node in nodes],
            return_exceptions=True,
        )
        for (node_id, _node), result in zip(nodes, results):
            if isinstance(result, Exception):
                logger.warning("Inbound stats collection failed for node %s: %s", node_id, result)
                continue
            if result is None:
                continue
            observed_at, counters = result
            try:
                quota_reached = await _store_inbound_counter_deltas(node_id, counters, observed_at)
                if quota_reached:
                    await _apply_pending_inbound_policy_node(node_id)
                    await apply_pending_inbound_limits()
            except Exception:
                logger.exception("Failed to persist inbound counters for node %s", node_id)
    finally:
        _inbound_usage_running = False


def _process_users_stats_response(
    stats_response,
    inbound_coefficients: dict[str, float] | None = None,
    default_coefficient: float = 1.0,
):
    """Return exact weighted byte deltas per user without discarding fractions.

    Inbound overrides replace (rather than multiply) the Node coefficient.
    Legacy identities without an inbound suffix inherit the Node coefficient.
    """
    inbound_coefficients = inbound_coefficients or {}
    raw_params = defaultdict(int)
    for stat in filter(attrgetter("value"), stats_response.stats):
        raw_params[stat.name] += stat.value

    def _safe_coefficient(raw, fallback: Decimal) -> Decimal:
        """Never discard already-read traffic because of a bad multiplier.

        User counters are read with reset=True, so a dropped sample is lost for
        good. A non-numeric/negative/non-finite multiplier falls back to the
        Node coefficient; an oversized one is clamped to the supported maximum.
        """
        try:
            value = Decimal(str(raw))
        except (ArithmeticError, ValueError, TypeError):
            return fallback
        if not value.is_finite() or value < 0:
            return fallback
        return min(value, Decimal(1000))

    node_coefficient = _safe_coefficient(default_coefficient, Decimal(1))
    weighted_by_uid: defaultdict[int, Decimal] = defaultdict(Decimal)
    invalid_uids = []
    for scoped_email, value in raw_params.items():
        uid_text = scoped_email
        coefficient = node_coefficient
        if "__pgin__" in scoped_email:
            uid_text, encoded_tag = scoped_email.rsplit("__pgin__", 1)
            try:
                padding = "=" * (-len(encoded_tag) % 4)
                inbound_tag = base64.urlsafe_b64decode(encoded_tag + padding).decode("utf-8")
            except (ValueError, UnicodeDecodeError):
                # Unknown inbound identity: still bill the user at the Node rate.
                inbound_tag = None
            if inbound_tag is not None and inbound_tag in inbound_coefficients:
                coefficient = _safe_coefficient(inbound_coefficients[inbound_tag], node_coefficient)
        try:
            uid = int(uid_text)
        except (ValueError, TypeError):
            invalid_uids.append(scoped_email)
            continue
        weighted_by_uid[uid] += Decimal(int(value)) * coefficient

    validated_params = [
        {"uid": uid, "exact_value": format(value.normalize(), "f")}
        for uid, value in weighted_by_uid.items()
        if value > 0
    ]
    return validated_params, invalid_uids


def _calculate_fractional_charge(exact_value: str | Decimal, carry: str | Decimal = 0) -> tuple[int, Decimal]:
    """Convert weighted bytes to integer billed bytes while preserving remainder."""
    exact = Decimal(str(exact_value)) + Decimal(str(carry))
    charged = int(exact.to_integral_value(rounding=ROUND_FLOOR))
    return charged, exact - Decimal(charged)


async def _apply_persistent_user_usage_fraction(node_id: int, params: list[dict]) -> list[dict]:
    """Apply persistent per-user/per-Node fractional byte carry atomically.

    The fractional remainder is kept in SQL so a restart or a new scheduler
    worker cannot silently discard sub-byte weighted usage.
    """
    if not params:
        return []

    user_ids = sorted({int(item["uid"]) for item in params})
    from datetime import UTC, datetime

    # A missing row can race with another worker's first insert. Retry the whole
    # transaction after the unique constraint chooses the winner.
    for attempt in range(3):
        try:
            async with GetDB() as db:
                valid_user_ids = set((await db.scalars(
                    select(User.id).where(User.id.in_(user_ids))
                )).all())
                if not valid_user_ids:
                    return []
                rows = (await db.execute(
                    select(NodeUserUsageFraction)
                    .where(
                        NodeUserUsageFraction.node_id == node_id,
                        NodeUserUsageFraction.user_id.in_(sorted(valid_user_ids)),
                    )
                    .with_for_update()
                )).scalars().all()
                by_uid = {int(row.user_id): row for row in rows}
                result = []
                now = datetime.now(UTC)
                for item in params:
                    uid = int(item["uid"])
                    if uid not in valid_user_ids:
                        continue
                    row = by_uid.get(uid)
                    carry = Decimal(str(row.fraction if row is not None else 0.0))
                    charged, remainder = _calculate_fractional_charge(item["exact_value"], carry)
                    if row is None:
                        db.add(NodeUserUsageFraction(
                            user_id=uid, node_id=node_id, fraction=float(remainder), updated_at=now,
                        ))
                    else:
                        row.fraction = float(remainder)
                        row.updated_at = now
                    if charged > 0:
                        result.append({"uid": uid, "value": charged})
                await db.commit()
                return result
        except IntegrityError:
            if attempt == 2:
                raise
            await asyncio.sleep(0.02 * (attempt + 1))
    return []


def _usage_job_hint(interval_env: str, interval: int) -> str:
    return (
        f"Lengthen {interval_env} (currently {interval}s) or cut node stats RPC latency. "
        "Raising UVICORN_WORKERS will not help — only one worker records usage."
    )


async def _await_usage_job(job_name: str, impl, interval: int, interval_env: str) -> None:
    # No global wait_for kill: get_stats uses reset=True, so cancelling mid-run drops traffic.
    start = time.monotonic()
    try:
        await impl()
    except asyncio.CancelledError:
        logger.warning("%s was cancelled", job_name)
    elapsed = time.monotonic() - start
    if interval > 0 and elapsed > interval:
        logger.warning(
            "%s took %.1fs which exceeds the %ss interval; later ticks will be skipped until this run finishes. %s",
            job_name,
            elapsed,
            interval,
            _usage_job_hint(interval_env, interval),
        )


async def _node_usage_coefficient(node: PasarGuardNode, node_id: int) -> float:
    now = time.monotonic()
    cached = _usage_coefficient_cache.get(node_id)
    if cached is not None and cached[1] > now:
        return cached[0]
    try:
        extra = await node.get_extra()
        raw_coeff = extra.get("usage_coefficient") if extra else None
        coeff = float(raw_coeff) if raw_coeff is not None else 1.0
    except Exception as exc:
        logger.warning("Failed to get extra data for node %s: %s", node_id, exc)
        coeff = cached[0] if cached is not None else 1.0
    _usage_coefficient_cache[node_id] = (coeff, now + USAGE_COEFFICIENT_TTL_S)
    return coeff


async def _collect_node_user_usage(node: PasarGuardNode, node_id: int) -> tuple[int, float, list]:
    """Fetch coefficient and user stats under one RPC slot so extra+stats overlap."""
    async with API_SEM:
        coeff_result, stats_result = await asyncio.gather(
            _node_usage_coefficient(node, node_id),
            get_users_stats(node, node_id),
            return_exceptions=True,
        )
    if isinstance(coeff_result, Exception):
        logger.warning("Failed to get extra data for node %s: %s", node_id, coeff_result)
        coeff = 1.0
    else:
        coeff = coeff_result
    if isinstance(stats_result, Exception):
        logger.warning("Failed to get stats for node %s: %s", node_id, stats_result)
        stats: list = []
    else:
        stats = stats_result
    return node_id, coeff, stats


async def _bounded_node_rpc(coro):
    async with API_SEM:
        return await coro


def invalidate_inbound_usage_coefficient_cache(node_id: int) -> None:
    _inbound_usage_coefficient_cache.pop(node_id, None)


async def _inbound_usage_coefficients(node_id: int | None) -> dict[str, float]:
    if node_id is None:
        return {}
    now = time.monotonic()
    cached = _inbound_usage_coefficient_cache.get(node_id)
    if cached is not None and cached[1] > now:
        return cached[0]
    try:
        async with GetDB() as db:
            rows = (await db.execute(
                select(NodeInboundPolicy.inbound_tag, NodeInboundPolicy.usage_coefficient).where(
                    NodeInboundPolicy.node_id == node_id,
                    NodeInboundPolicy.usage_coefficient_override.is_(True),
                )
            )).all()
            shared = (await db.execute(
                select(InboundCoefficient.inbound_tag, InboundCoefficient.usage_coefficient)
                .where(InboundCoefficient.usage_coefficient != 1.0)
            )).all()
        # Panel-wide multiplier first; a per-node override wins.
        coefficients = {tag: float(value) for tag, value in [*shared, *rows]}
    except Exception:
        logger.exception("Failed to load per-inbound usage coefficients for node %s", node_id)
        if cached is not None:
            return cached[0]
        raise
    _inbound_usage_coefficient_cache[node_id] = (coefficients, now + USAGE_COEFFICIENT_TTL_S)
    return coefficients


_pending_user_exact: dict[int, dict[int, Decimal]] = {}


async def get_users_stats(node: PasarGuardNode, node_id: int | None = None):
    """Fetch and fold user stats with inbound override and Node fallback multipliers."""
    node_label = node_id if node_id is not None else getattr(node, "node_id", "unknown")
    try:
        # Caller holds API_SEM so extra+stats can share one slot without deadlock.
        # Load the billing multipliers before issuing reset=True. If the DB is
        # unavailable and no cached coefficients exist, keep Xray counters intact.
        coefficients = await _inbound_usage_coefficients(node_id)
        node_coefficient = await _node_usage_coefficient(node, node_id) if node_id is not None else 1.0
        stats_response = await node.get_stats(stat_type=StatType.UsersStat, reset=True, timeout=30)
        exact_params, invalid_uids = await asyncio.to_thread(
            _process_users_stats_response, stats_response, coefficients, node_coefficient
        )
        if node_id is not None:
            # Counters were just read with reset=True. Keep the weighted bytes in a
            # per-node buffer until the DB write succeeds, so a transient DB error
            # cannot permanently drop this sample (it is merged into the next tick).
            pending = _pending_user_exact.setdefault(node_id, {})
            for item in exact_params:
                uid = int(item["uid"])
                pending[uid] = pending.get(uid, Decimal(0)) + Decimal(str(item["exact_value"]))
            exact_params = [{"uid": u, "exact_value": str(v)} for u, v in pending.items()]
        validated_params = await _apply_persistent_user_usage_fraction(node_id, exact_params) if node_id is not None else [
            {"uid": int(item["uid"]), "value": int(Decimal(item["exact_value"]).to_integral_value(rounding=ROUND_FLOOR))}
            for item in exact_params
        ]
        if node_id is not None:
            _pending_user_exact.pop(node_id, None)
        # Mark these deltas as fully weighted. Downstream aggregation/history
        # must not multiply them by the Node coefficient a second time.
        for item in validated_params:
            item["_pg_coefficient_applied"] = True

        if invalid_uids:
            for uid in invalid_uids:
                logger.warning("Skipping invalid UID: %s", uid)

        return validated_params
    except NodeAPIError as e:
        logger.error("Failed to get users stats from node %s, error: %s", node_label, e.detail)
        return []
    except Exception as e:
        logger.error("Failed to get users stats from node %s, unknown error: %s", node_label, e)
        return []


def _process_outbounds_stats_response(stats_response):
    """Fold outbound uplink/downlink stats into per-row params, keeping each outbound tag."""
    params = [
        {"tag": stat.name, "up": stat.value, "down": 0}
        if stat.type == "uplink"
        else {"tag": stat.name, "up": 0, "down": stat.value}
        for stat in filter(attrgetter("value"), stats_response.stats)
    ]
    return params


async def get_outbounds_stats(node: PasarGuardNode, node_id: int | None = None):
    """Fetch and fold outbound stats from one node. Dict folding stays on the event loop."""
    node_label = node_id if node_id is not None else getattr(node, "node_id", "unknown")
    try:
        # Caller holds API_SEM so node RPCs stay bounded.
        stats_response = await node.get_stats(stat_type=StatType.Outbounds, reset=True, timeout=10)
        return _process_outbounds_stats_response(stats_response)
    except NodeAPIError as e:
        logger.error("Failed to get outbounds stats from node %s, error: %s", node_label, e.detail)
        return []
    except Exception as e:
        logger.error("Failed to get outbounds stats from node %s, unknown error: %s", node_label, e)
        return []


async def calculate_admin_usage(users_usage: list) -> tuple[dict, set[int]]:
    if not users_usage:
        return {}, set()

    # Get unique user IDs from users_usage
    uids = {int(user_usage["uid"]) for user_usage in users_usage}

    async with GetDB() as db:
        # Resolve user ownership and the immutable creator chain in one bounded lookup.
        user_admin_pairs = []
        for uid_batch in _chunked(list(uids), USER_ADMIN_LOOKUP_BATCH_SIZE):
            stmt = select(User.id, User.admin_id).where(User.id.in_(uid_batch))
            result = await db.execute(stmt)
            user_admin_pairs.extend(result.fetchall())
        admin_rows = (await db.execute(select(Admin.id, Admin.created_by_admin_id))).all()

    user_admin_map = {uid: admin_id for uid, admin_id in user_admin_pairs}
    parent_map = {admin_id: parent_id for admin_id, parent_id in admin_rows}

    admin_usage = defaultdict(int)
    for user_usage in users_usage:
        admin_id = user_admin_map.get(int(user_usage["uid"]))
        if not admin_id:
            continue
        value = int(user_usage["value"])
        current_id = admin_id
        visited = set()
        while current_id and current_id not in visited:
            visited.add(current_id)
            admin_usage[current_id] += value
            current_id = parent_map.get(current_id)

    return admin_usage, set(user_admin_map.keys())


async def calculate_users_usage(api_params: dict, usage_coefficient: dict) -> list:
    """Aggregate user usage across nodes with coefficients applied."""
    if not api_params:
        return []

    users_usage: dict[int, int] = defaultdict(int)
    for node_id, params in api_params.items():
        if not params:
            continue
        coeff = usage_coefficient.get(node_id, 1)
        for param in params:
            # Stats from the real Node API are fully weighted per inbound.
            # Keep the Node-wide multiplier only for legacy/raw adapters.
            effective_coeff = 1.0 if param.get("_pg_coefficient_applied") else coeff
            users_usage[int(param["uid"])] += int(param["value"] * effective_coeff)

    return [{"uid": uid, "value": value} for uid, value in users_usage.items()]


async def _record_user_usages_impl():
    """
    Internal implementation of record_user_usages.
    Separated to allow timeout wrapper.
    """
    job_start_time = time.time()
    try:
        flushed_rows = await flush_user_usage_history_if_due()
        if flushed_rows:
            logger.debug("Flushed %s due node user usage history rows", flushed_rows)
    except Exception:
        logger.exception("Failed to flush due node user usage history; pending rows will be retried")

    nodes: tuple[int, PasarGuardNode] = await node_manager.get_healthy_nodes()

    if not nodes:
        logger.debug("No healthy nodes found, skipping user usage recording")
        return

    logger.debug(f"Starting user usage recording for {len(nodes)} nodes")

    try:
        collected = await asyncio.gather(
            *[_collect_node_user_usage(node, node_id) for node_id, node in nodes],
            return_exceptions=True,
        )
        usage_coefficient = {}
        api_params = {}
        for i, result in enumerate(collected):
            node_id = nodes[i][0]
            if isinstance(result, Exception):
                logger.warning("Failed to collect usage for node %s: %s", node_id, result)
                usage_coefficient[node_id] = 1.0
                api_params[node_id] = []
                continue
            _, coeff, stats = result
            usage_coefficient[node_id] = coeff
            api_params[node_id] = stats

        users_usage = await calculate_users_usage(api_params, usage_coefficient)
        if not users_usage:
            logger.debug("No user usage to record")
            return

        admin_usage, valid_user_ids = await calculate_admin_usage(users_usage)
        if not valid_user_ids:
            logger.warning("Skipping user usage recording; no matching users found for received stats")
            return

        # Filter valid users - only include users with actual non-zero traffic
        valid_users_usage = [
            usage for usage in users_usage if int(usage["uid"]) in valid_user_ids and usage["value"] > 0
        ]

        # Update User table with concurrency control
        if valid_users_usage:
            await update_users_traffic(valid_users_usage)
            try:
                await touch_users_online_at([int(usage["uid"]) for usage in valid_users_usage])
            except Exception:
                # Traffic totals are authoritative. A delayed online timestamp is
                # preferable to aborting the rest of the usage accounting cycle.
                logger.exception("Failed to update throttled user online timestamps")
            logger.debug(f"Updated {len(valid_users_usage)} users")

        # Update Admin table with concurrency control
        if admin_usage:
            admin_data = [{"admin_id": aid, "value": val} for aid, val in sorted(admin_usage.items())]
            admin_stmt = (
                update(Admin)
                .where(Admin.id == bindparam("admin_id"))
                .values(used_traffic=Admin.used_traffic + bindparam("value"))
                .execution_options(synchronize_session=False)
            )
            async with JOB_SEM:
                await safe_execute(admin_stmt, admin_data)
            logger.debug(f"Updated {len(admin_data)} admins")
            try:
                await enforce_admin_limits_now(logger=logger)
            except Exception:
                logger.exception("Failed to enforce admin limits after usage recording")
        if not (await general_settings()).usage.record_node_usage:
            return

        # Batch all node user usage writes into single operation
        # Filter params to only valid users
        filtered_node_params = {}
        for node_id, params in api_params.items():
            filtered_params = [param for param in params if int(param["uid"]) in valid_user_ids]
            if filtered_params:
                filtered_node_params[node_id] = filtered_params

        if filtered_node_params:
            await record_user_stats(filtered_node_params, usage_coefficient)
            total_records = sum(len(params) for params in filtered_node_params.values())
            logger.debug(f"Processed {total_records} node user usage deltas across {len(filtered_node_params)} nodes")

        job_duration = time.time() - job_start_time
        logger.debug(
            f"User usage recording completed in {job_duration:.2f}s: "
            f"{len(valid_users_usage)} users, {len(admin_usage)} admins, "
            f"{len(filtered_node_params)} nodes"
        )

    except Exception:
        job_duration = time.time() - job_start_time
        logger.exception(f"User usage recording failed after {job_duration:.2f}s")
        raise


async def record_user_usages():
    """Record user usages. Overlapping ticks are skipped; there is no global kill.

    ``get_stats(..., reset=True)`` zeros node counters, so a 120s cancel after
    that drop can lose traffic. If this job is skipped, lengthen
    JOB_RECORD_USER_USAGES_INTERVAL or cut node RPC latency — extra Uvicorn
    workers will not help.
    """
    global _user_usage_running
    if _user_usage_running:
        logger.warning(
            "record_user_usages skipped; previous run still in progress. %s",
            _usage_job_hint("JOB_RECORD_USER_USAGES_INTERVAL", job_settings.record_user_usages_interval),
        )
        return

    _user_usage_running = True
    try:
        await _await_usage_job(
            "record_user_usages",
            _record_user_usages_impl,
            job_settings.record_user_usages_interval,
            "JOB_RECORD_USER_USAGES_INTERVAL",
        )
    finally:
        _user_usage_running = False


async def _record_node_usages_impl():
    """
    Internal implementation of record_node_usages.
    Separated to allow timeout wrapper.
    """
    job_start_time = time.time()
    nodes = await node_manager.get_healthy_nodes()

    if not nodes:
        logger.debug("No healthy nodes found, skipping node usage recording")
        return

    logger.debug(f"Starting node usage recording for {len(nodes)} nodes")

    try:
        # Get healthy nodes and gather stats directly
        stats_results = await asyncio.gather(
            *[_bounded_node_rpc(get_outbounds_stats(node, node_id)) for node_id, node in nodes],
            return_exceptions=True,
        )
        api_params = {}
        for i, result in enumerate(stats_results):
            node_id = nodes[i][0]
            if isinstance(result, Exception):
                logger.warning(f"Failed to get outbounds stats for node {node_id}: {result}")
                api_params[node_id] = []
            else:
                api_params[node_id] = result

        # Calculate per-node totals
        node_totals = {
            node_id: {
                "up": sum(param["up"] for param in params),
                "down": sum(param["down"] for param in params),
            }
            for node_id, params in api_params.items()
        }

        # Calculate system totals from node totals
        total_up = sum(node_data["up"] for node_data in node_totals.values())
        total_down = sum(node_data["down"] for node_data in node_totals.values())

        if not (total_up or total_down):
            logger.debug("No node usage to record")
            return

        # Update each node's uplink/downlink with concurrency control
        node_update_params = [
            {"node_id": node_id, "up": node_data["up"], "down": node_data["down"]}
            for node_id, node_data in sorted(node_totals.items())
            if node_data["up"] or node_data["down"]
        ]

        if node_update_params:
            node_update_stmt = (
                update(Node)
                .where(Node.id == bindparam("node_id"))
                .values(uplink=Node.uplink + bindparam("up"), downlink=Node.downlink + bindparam("down"))
                .execution_options(synchronize_session=False)
            )
            async with JOB_SEM:
                await safe_execute(node_update_stmt, node_update_params)
            logger.debug(f"Updated {len(node_update_params)} nodes")

        # Update system totals with concurrency control
        system_update_stmt = update(System).values(
            uplink=System.uplink + total_up, downlink=System.downlink + total_down
        )
        async with JOB_SEM:
            await safe_execute(system_update_stmt)

        usage = (await general_settings()).usage
        if not (usage.record_node_usage or usage.record_outbound_usage):
            return

        # One bucket for both histories, so a tick that crosses a boundary keeps them aligned
        created_at = _get_time_bucket()
        if usage.record_node_usage:
            await record_node_stats_batched(api_params, created_at)

        if usage.record_outbound_usage:
            try:
                await record_outbound_stats_batched(api_params, created_at)
            except Exception:
                # Node totals are already recorded; per-outbound history is optional
                logger.exception("Failed to record node outbound usage history")

        job_duration = time.time() - job_start_time
        logger.debug(
            f"Node usage recording completed in {job_duration:.2f}s: "
            f"{len(node_update_params)} nodes, total: {total_up + total_down} bytes"
        )

    except Exception:
        job_duration = time.time() - job_start_time
        logger.exception(f"Node usage recording failed after {job_duration:.2f}s")
        raise


async def record_node_usages():
    """Record node usages. Same skip rules as ``record_user_usages``."""
    global _node_usage_running
    if _node_usage_running:
        logger.warning(
            "record_node_usages skipped; previous run still in progress. %s",
            _usage_job_hint("JOB_RECORD_NODE_USAGES_INTERVAL", job_settings.record_node_usages_interval),
        )
        return

    _node_usage_running = True
    try:
        await _await_usage_job(
            "record_node_usages",
            _record_node_usages_impl,
            job_settings.record_node_usages_interval,
            "JOB_RECORD_NODE_USAGES_INTERVAL",
        )
    finally:
        _node_usage_running = False


if runtime_settings.role.runs_node:
    scheduler.add_job(
        reconcile_pending_inbound_policies,
        "interval",
        seconds=30,
        coalesce=True,
        max_instances=1,
        id="reconcile_pending_inbound_policies",
        replace_existing=True,
    )
    scheduler.add_job(
        record_user_usages,
        "interval",
        seconds=job_settings.record_user_usages_interval,
        start_date=dt.now(UTC) + td(seconds=30),
        coalesce=True,
        max_instances=1,
        id="record_user_usages",
        replace_existing=True,
    )

    scheduler.add_job(
        record_node_usages,
        "interval",
        seconds=job_settings.record_node_usages_interval,
        start_date=dt.now(UTC) + td(seconds=15),
        coalesce=True,
        max_instances=1,
        id="record_node_usages",
        replace_existing=True,
    )

    scheduler.add_job(
        record_inbound_usages,
        "interval",
        seconds=job_settings.record_node_usages_interval,
        start_date=dt.now(UTC) + td(seconds=45),
        coalesce=True,
        max_instances=1,
        id="record_inbound_usages",
        replace_existing=True,
    )
