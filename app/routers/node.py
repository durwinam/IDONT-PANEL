import asyncio
import re
from datetime import UTC, datetime
from time import perf_counter
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from PasarGuardNodeBridge import NodeAPIError
from sse_starlette.sse import EventSourceResponse

from app.db import AsyncSession, GetDB, get_db
from app.db.models import Node, NodeInboundPolicy, NodeInboundUsage, NodeStatus, NodeWarpProfile
from app.models.admin import AdminDetails
from app.models.node_inbound import NodeInboundPolicyUpdate, NodeInboundPolicyView
from app.models.warp import WarpProfileCreate, WarpProfileUpdate, WarpProfileView
from app.models.node import (
    BulkNodesActionResponse,
    BulkNodeSelection,
    NodeClearUsageQuery,
    NodeCoreUpdate,
    NodeCreate,
    NodeDetailsResponse,
    NodeGeoFilesUpdate,
    NodeListQuery,
    NodeModify,
    NodeOutboundUsageQuery,
    NodeInboundUsageQuery,
    NodeResponse,
    NodeSettings,
    NodeSimpleListQuery,
    NodesResponse,
    NodesSimpleResponse,
    NodeStatsPeriodQuery,
    NodeUsageQuery,
    RemoveNodesResponse,
    UsageTable,
    UserIPList,
    UserIPListAll,
)
from app.models.ordering import ReorderRequest
from app.models.stats import (
    NodeOutboundsLatencyResponse,
    NodeOutboundUsageStatsList,
    NodeInboundUsageStatsList,
    NodeRealtimeStats,
    NodeStatsList,
    NodeUsageStatsList,
    UserCountMetric,
    UserCountMetricStatsList,
    validate_user_count_metric_scope,
)
from app.nats.node_rpc import node_nats_client
from app.operation import OperatorType
from app.operation.node import NodeOperation
from app.core.manager import core_manager
from app.utils import responses
from app.utils.logger import get_logger
from config import runtime_settings

from .authentication import oauth2_scheme, require_permission, require_permission_for_request
from .dependencies import (
    get_node_clear_usage_query,
    get_node_list_query,
    get_node_outbound_usage_query,
    get_node_inbound_usage_query,
    get_node_simple_list_query,
    get_node_stats_period_query,
    get_node_usage_query,
)

node_operator = NodeOperation(operator_type=OperatorType.API)
logger = get_logger("node-router")

async def _ensure_warp_inbounds_available(
    db: AsyncSession,
    node_id: int,
    inbound_tags: list[str],
    *,
    exclude_profile_id: int | None = None,
) -> None:
    """Prevent two enabled WARP profiles on one Node from claiming the same inbound."""
    query = select(NodeWarpProfile).where(NodeWarpProfile.node_id == node_id, NodeWarpProfile.enabled.is_(True))
    if exclude_profile_id is not None:
        query = query.where(NodeWarpProfile.id != exclude_profile_id)
    existing = (await db.scalars(query)).all()
    requested = set(inbound_tags)
    conflicts = sorted({tag for profile in existing for tag in profile.inbound_tags if tag in requested})
    if conflicts:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "An inbound can be assigned to only one enabled WARP profile per Node",
                "inbound_tags": conflicts,
            },
        )



def _node_supports_scoped_user_stats(version: str | None) -> bool:
    if not version:
        return False
    match = re.match(r"^v?(\d+)\.(\d+)\.(\d+)", version.strip())
    if not match:
        return False
    return tuple(map(int, match.groups())) >= (0, 5, 8)


class MTProtoCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    listen_host: str = Field(default="0.0.0.0", max_length=255)
    public_host: str | None = Field(default=None, max_length=253)
    port: int = Field(ge=1, le=65535)
    domain: str = Field(min_length=3, max_length=253)
    secret: str | None = Field(default=None, min_length=32, max_length=256)
    enabled: bool = True


class MTProtoSecretRequest(BaseModel):
    domain: str = Field(min_length=3, max_length=253)


class MTProtoEnabledRequest(BaseModel):
    enabled: bool


class MTProtoInboundRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    listen_host: str = Field(default="0.0.0.0", max_length=255)
    public_host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    domain: str = Field(min_length=3, max_length=253)
    enabled: bool = True


class MTProtoClientRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    secret: str | None = Field(default=None, min_length=32, max_length=256)
    enabled: bool = True
    quota: str | None = Field(default=None, max_length=32)
    quota_reset: str = Field(default="none", pattern="^(none|monthly)$")
    expires: str | None = Field(default=None, max_length=64)

class MTProtoClientEnabledRequest(BaseModel):
    enabled: bool

router = APIRouter(tags=["Node"], prefix="/api/node", responses={401: responses._401, 403: responses._403})


async def _node_logs_local(node_id: int, request: Request) -> EventSourceResponse:
    context_manager = await node_operator.get_logs(node_id=node_id)

    async def event_generator() -> AsyncGenerator[str]:
        try:
            async with context_manager() as log_queue:
                while True:
                    if await request.is_disconnected():
                        break

                    item = await log_queue.get()
                    # Check if we received an error
                    if isinstance(item, NodeAPIError):
                        raise item
                    # Process the log message
                    yield f"{item}"
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception("Failed to stream local node logs", extra={"node_id": node_id})

    return EventSourceResponse(event_generator())


async def _node_logs_remote(node_id: int, request: Request) -> EventSourceResponse:
    async def event_generator() -> AsyncGenerator[str]:
        sub = None
        stop_subject = None
        nc = await node_nats_client.get_client()
        if not nc:
            yield "Error retrieving logs: NATS not available\n"
            return

        try:
            stream_info = await node_nats_client.request("start_logs", {"node_id": node_id})
            subject = stream_info.get("subject")
            stop_subject = stream_info.get("stop_subject")
            if not subject or not stop_subject:
                yield "Error retrieving logs: invalid stream response\n"
                return

            sub = await nc.subscribe(subject)

            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await sub.next_msg(timeout=1)
                except TimeoutError:
                    continue
                yield msg.data.decode()
        except asyncio.CancelledError:
            pass
        except Exception:
            logger.exception("Failed to stream remote node logs", extra={"node_id": node_id})
        finally:
            if stop_subject:
                try:
                    await nc.publish(stop_subject, b"stop")
                except Exception:
                    pass
            if sub:
                try:
                    await sub.unsubscribe()
                except Exception:
                    pass

    return EventSourceResponse(event_generator())


_node_logs_handler = _node_logs_local if runtime_settings.role.runs_node else _node_logs_remote


@router.get("/settings", response_model=NodeSettings)
async def get_node_settings(_: AdminDetails = Depends(require_permission("nodes", "read"))):
    """Retrieve the current node settings."""
    return NodeSettings()


@router.get("/usage", response_model=NodeUsageStatsList)
async def get_usage(
    query: Annotated[NodeUsageQuery, Depends(get_node_usage_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve usage statistics for nodes within a specified date range."""
    return await node_operator.get_usage(db=db, query=query)


@router.get("/usage/outbounds", response_model=NodeOutboundUsageStatsList)
async def get_outbound_usage(
    query: Annotated[NodeOutboundUsageQuery, Depends(get_node_outbound_usage_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve usage per outbound tag, over all nodes or one, within a date range."""
    return await node_operator.get_outbound_usage(db=db, query=query)


@router.get("/usage/inbounds", response_model=NodeInboundUsageStatsList)
async def get_inbound_usage(
    query: Annotated[NodeInboundUsageQuery, Depends(get_node_inbound_usage_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve per-inbound upload/download history for all nodes or one node."""
    return await node_operator.get_inbound_usage(db=db, query=query)


@router.get("/user_counts/{metric}", response_model=UserCountMetricStatsList)
async def get_user_count_metric(
    metric: UserCountMetric,
    query: Annotated[NodeUsageQuery, Depends(get_node_usage_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve one user activity/status count metric from node user usage rows."""
    try:
        validate_user_count_metric_scope(metric, node_id=query.node_id, group_by_node=query.group_by_node)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    return await node_operator.get_user_count_metric(db=db, metric=metric, query=query)


@router.get("s", response_model=NodesResponse)
async def get_nodes(
    query: Annotated[NodeListQuery, Depends(get_node_list_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "read")),
):
    """Retrieve a list of all nodes. Accessible only to authorized admins."""

    return await node_operator.get_db_nodes(db=db, query=query)


@router.get(
    "s/simple",
    response_model=NodesSimpleResponse,
    summary="Get lightweight node list",
    description="Returns only id and name for nodes. Optimized for dropdowns and autocomplete.",
)
async def get_nodes_simple(
    query: Annotated[NodeSimpleListQuery, Depends(get_node_simple_list_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "read_simple")),
):
    """Get lightweight node list with only id and name"""
    return await node_operator.get_nodes_simple(db=db, query=query)


@router.post("s/reconnect")
async def reconnect_all_node(
    core_id: int | None = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "reconnect")),
):
    """
    Trigger reconnection for all nodes or a specific core.
    """
    await node_operator.restart_all_node(db=db, admin=admin, core_id=core_id)
    return {}


@router.put("s/order", status_code=status.HTTP_204_NO_CONTENT)
async def reorder_nodes(
    payload: ReorderRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update")),
):
    """Persist the display order of nodes."""
    await node_operator.reorder_nodes(db, payload.ordered_ids, admin)


@router.post(
    "",
    response_model=NodeResponse,
    responses={409: responses._409},
    status_code=status.HTTP_201_CREATED,
)
async def create_node(
    new_node: NodeCreate,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "create")),
):
    """Create a new node to the database."""
    return await node_operator.create_node(db, new_node, admin)


@router.get("/{node_id}", response_model=NodeDetailsResponse)
async def get_node(
    node_id: int, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update"))
):
    """Retrieve details of a specific node by its ID."""
    return await node_operator.get_validated_node(db=db, node_id=node_id)


@router.post("/{node_id}/update")
async def update_node(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    return await node_operator.update_node(db=db, node_id=node_id)


@router.post("/{node_id}/core_update")
async def update_core(
    node_id: int,
    node_core_update: NodeCoreUpdate,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    return await node_operator.update_core(db=db, node_id=node_id, node_core_update=node_core_update)


@router.post("/{node_id}/geofiles")
async def update_geofiles(
    node_id: int,
    node_geofiles_update: NodeGeoFilesUpdate,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    return await node_operator.update_geofiles(db=db, node_id=node_id, node_geofiles_update=node_geofiles_update)


@router.put("/{node_id}", response_model=NodeResponse)
async def modify_node(
    modified_node: NodeModify,
    node_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update")),
):
    """Modify a node's details. Only accessible to authorized admins."""
    return await node_operator.modify_node(db, node_id=node_id, modified_node=modified_node, admin=admin)


@router.post("/{node_id}/reset", response_model=NodeResponse)
async def reset_node_usage(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update")),
):
    """
    Reset node traffic usage (uplink and downlink).
    Creates a log entry in node_usage_reset_logs table.
    Only accessible to authorized admins.
    """
    return await node_operator.reset_node_usage(db, node_id=node_id, admin=admin)


@router.post("/{node_id}/reconnect")
async def reconnect_node(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "reconnect")),
):
    """Trigger a reconnection for the specified node. Only accessible to authorized admins."""
    await node_operator.restart_node(db, node_id, admin)
    return {}


@router.put("/{node_id}/sync")
async def sync_node(
    node_id: int,
    flush_users: bool = True,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update")),
):
    return await node_operator.sync_node_users(db, node_id=node_id, flush_users=flush_users)


@router.delete("/{node_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_node(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "delete")),
):
    """Remove a node and remove it from xray in the background."""
    await node_operator.remove_node(db=db, node_id=node_id, admin=admin)
    return {}


@router.get("/{node_id}/logs")
async def node_logs(node_id: int, request: Request, token: str | None = Depends(oauth2_scheme)):
    """
    Stream logs for a specific node as Server-Sent Events.
    """
    async with GetDB() as db:
        await require_permission_for_request(request, db, token, "nodes", "logs")

    return await _node_logs_handler(node_id, request)


@router.get("/{node_id}/stats", response_model=NodeStatsList)
async def get_node_stats_periodic(
    node_id: int,
    query: Annotated[NodeStatsPeriodQuery, Depends(get_node_stats_period_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    return await node_operator.get_node_stats_periodic(db, node_id=node_id, query=query)


@router.get("/{node_id}/realtime_stats", response_model=NodeRealtimeStats)
async def realtime_node_stats(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve live Node metrics and persist a successful Panel-to-Node heartbeat."""
    started = perf_counter()
    stats = await node_operator.get_node_system_stats(node_id=node_id)
    latency_ms = max(0, round((perf_counter() - started) * 1000))
    node = (await db.execute(select(Node).where(Node.id == node_id))).scalar_one_or_none()
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    now = datetime.now(UTC)
    node.last_seen_at = now
    node.last_latency_ms = latency_ms
    await db.commit()
    connected_since = node.last_status_change
    if connected_since is not None and connected_since.tzinfo is None:
        connected_since = connected_since.replace(tzinfo=UTC)
    connection_duration = max(0, int((now - connected_since).total_seconds())) if node.status == NodeStatus.connected and connected_since else None
    return stats.model_copy(update={
        "last_seen_at": now,
        "last_latency_ms": latency_ms,
        "connection_duration_seconds": connection_duration,
    })


@router.get("/{node_id}/outbounds_latency", response_model=NodeOutboundsLatencyResponse)
async def node_outbounds_latency(
    node_id: int,
    name: str = "",
    timeout: int | None = None,
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve outbound latency for one outbound or all outbounds of a node."""
    return await node_operator.get_outbounds_latency(node_id=node_id, name=name, timeout=timeout)


@router.get("s/realtime_stats", response_model=dict[int, NodeRealtimeStats | None])
async def realtime_nodes_stats(_: AdminDetails = Depends(require_permission("nodes", "stats"))):
    """Retrieve nodes real-time statistics."""
    return await node_operator.get_nodes_system_stats()


@router.get("/online_stats/{user_id}/ip", response_model=UserIPListAll)
async def user_online_ip_list_all_nodes(
    user_id: int, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "stats"))
):
    """Retrieve user ips from all nodes."""
    return await node_operator.get_user_ip_list_all_nodes(db=db, user_id=user_id)


@router.get("/{node_id}/online_stats/{user_id}", response_model=dict[int, int])
async def user_online_stats(
    node_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve user online stats by node."""
    return await node_operator.get_user_online_stats_by_node(db=db, node_id=node_id, user_id=user_id)


@router.get("/{node_id}/online_stats/{user_id}/ip", response_model=UserIPList)
async def user_online_ip_list(
    node_id: int,
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "stats")),
):
    """Retrieve user ips by node."""
    return await node_operator.get_user_ip_list_by_node(db=db, node_id=node_id, user_id=user_id)


@router.delete(
    "s/clear_usage_data/{table}",
    summary="Clear usage data from a specified table",
)
async def clear_usage_data(
    table: UsageTable,
    query: Annotated[NodeClearUsageQuery, Depends(get_node_clear_usage_query)],
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "delete")),
):
    """
    Deletes **all rows** from the selected usage data table. Use with caution.

    Allowed tables:
        - `node_user_usages`: Deletes user-specific node usage traffic records.
        - `node_usages`: Deletes node-level aggregated traffic (uplink/downlink) records.

    **Optional filters:**
        - `start`: ISO 8601 timestamp to filter from (inclusive)
        - `end`: ISO 8601 timestamp to filter to (exclusive)

    ⚠️ This operation is irreversible. Ensure correct usage in production environments.
    """
    return await node_operator.clear_usage_data(db, table, query)


@router.post(
    "s/bulk/delete",
    response_model=RemoveNodesResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_delete_nodes(
    bulk_nodes: BulkNodeSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "delete")),
):
    """Delete selected nodes by ID."""
    return await node_operator.bulk_remove_nodes(db, bulk_nodes, admin)


@router.post(
    "s/bulk/disable",
    response_model=BulkNodesActionResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_disable_nodes(
    bulk_nodes: BulkNodeSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update")),
):
    """Disable selected nodes by ID."""
    return await node_operator.bulk_set_nodes_status(db, bulk_nodes, admin, status=NodeStatus.disabled)


@router.post(
    "s/bulk/enable",
    response_model=BulkNodesActionResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_enable_nodes(
    bulk_nodes: BulkNodeSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update")),
):
    """Enable selected nodes by ID."""
    return await node_operator.bulk_set_nodes_status(db, bulk_nodes, admin, status=NodeStatus.connected)


@router.post(
    "s/bulk/reset",
    response_model=BulkNodesActionResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_reset_nodes_usage(
    bulk_nodes: BulkNodeSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update")),
):
    """Reset usage for selected nodes by ID."""
    return await node_operator.bulk_reset_nodes_usage(db, bulk_nodes, admin)


@router.post(
    "s/bulk/reconnect",
    response_model=BulkNodesActionResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_reconnect_nodes(
    bulk_nodes: BulkNodeSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "reconnect")),
):
    """Reconnect selected nodes by ID."""
    return await node_operator.bulk_restart_nodes(db, bulk_nodes, admin)


@router.post(
    "s/bulk/update",
    response_model=BulkNodesActionResponse,
    responses={400: responses._400, 403: responses._403, 404: responses._404},
)
async def bulk_update_nodes(
    bulk_nodes: BulkNodeSelection,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    """Update selected nodes by ID."""
    return await node_operator.bulk_update_nodes(db, bulk_nodes, admin)


@router.get("/{node_id}/warp/profiles", response_model=list[WarpProfileView])
async def get_node_warp_profiles(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "read")),
):
    await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    result = await db.execute(
        select(NodeWarpProfile).where(NodeWarpProfile.node_id == node_id).order_by(NodeWarpProfile.id)
    )
    return [
        WarpProfileView(
            id=item.id, node_id=item.node_id, tag=item.tag, inbound_tags=item.inbound_tags,
            enabled=item.enabled, updated_at=item.updated_at,
            has_private_key=bool(item.outbound_config.get("settings", {}).get("secretKey")),
        )
        for item in result.scalars().all()
    ]


@router.post("/{node_id}/warp/profiles", response_model=WarpProfileView, status_code=status.HTTP_201_CREATED)
async def create_node_warp_profile(
    node_id: int,
    payload: WarpProfileCreate,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    core_id = node.core_config_id or 1
    cores = await core_manager.get_cores({core_id, 1})
    core = cores.get(core_id) or cores.get(1)
    if core is None or getattr(getattr(core, "type", None), "value", None) != "xray":
        raise HTTPException(status_code=409, detail="WARP profiles require an Xray core")
    unknown = sorted(set(payload.inbound_tags) - set(core.inbounds))
    if unknown:
        raise HTTPException(status_code=404, detail={"message": "Unknown inbound tags", "tags": unknown})
    # Serialize profile mutations per Node on databases that support row locks.
    await db.scalar(select(Node.id).where(Node.id == node_id).with_for_update())
    if payload.enabled:
        await _ensure_warp_inbounds_available(db, node_id, payload.inbound_tags)
    duplicate = await db.scalar(
        select(NodeWarpProfile.id).where(NodeWarpProfile.node_id == node_id, NodeWarpProfile.tag == payload.tag)
    )
    if duplicate:
        raise HTTPException(status_code=409, detail="A WARP profile with this tag already exists")
    item = NodeWarpProfile(
        node_id=node_id, tag=payload.tag, inbound_tags=payload.inbound_tags,
        outbound_config=payload.outbound_config, enabled=payload.enabled,
    )
    db.add(item)
    await db.commit()
    await db.refresh(item)
    if node.status == NodeStatus.connected and item.enabled:
        try:
            await node_operator.connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
            await db.refresh(node)
            if node.status != NodeStatus.connected:
                raise RuntimeError(f"Node did not return to connected state: {node.status}")
        except Exception as exc:
            logger.exception("WARP profile apply failed on node %s; reverting profile %s", node_id, item.tag)
            # The Node must never be left with DB state that claims a profile is
            # active when the runtime rejected it. Revert the DB mutation first,
            # then attempt to re-apply the last known-good configuration.
            await db.delete(item)
            await db.commit()
            try:
                await node_operator.connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
                await db.refresh(node)
            except Exception:
                logger.exception("WARP create rollback sync also failed for node %s", node_id)
            raise HTTPException(status_code=502, detail="Node rejected the WARP profile. The profile was rolled back in the Panel database; verify Node synchronization.") from exc
    return WarpProfileView(
        id=item.id, node_id=item.node_id, tag=item.tag, inbound_tags=item.inbound_tags,
        enabled=item.enabled, updated_at=item.updated_at,
        has_private_key=bool(item.outbound_config.get("settings", {}).get("secretKey")),
    )


@router.patch("/{node_id}/warp/profiles/{profile_id}", response_model=WarpProfileView)
async def update_node_warp_profile(
    node_id: int,
    profile_id: int,
    payload: WarpProfileUpdate,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    item = await db.scalar(
        select(NodeWarpProfile).where(NodeWarpProfile.id == profile_id, NodeWarpProfile.node_id == node_id).with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="WARP profile not found")
    changes = payload.model_dump(exclude_unset=True)
    previous_state = {
        "inbound_tags": list(item.inbound_tags),
        "outbound_config": item.outbound_config,
        "enabled": item.enabled,
        "updated_at": item.updated_at,
    }
    await db.scalar(select(Node.id).where(Node.id == node_id).with_for_update())
    target_enabled = item.enabled if changes.get("enabled") is None else changes["enabled"]
    target_inbounds = item.inbound_tags if changes.get("inbound_tags") is None else changes["inbound_tags"]
    if target_enabled:
        await _ensure_warp_inbounds_available(
            db, node_id, target_inbounds, exclude_profile_id=item.id
        )
    if "inbound_tags" in changes:
        core_id = node.core_config_id or 1
        cores = await core_manager.get_cores({core_id, 1})
        core = cores.get(core_id) or cores.get(1)
        if core is None or getattr(getattr(core, "type", None), "value", None) != "xray":
            raise HTTPException(status_code=409, detail="WARP profiles require an Xray core")
        unknown = sorted(set(changes["inbound_tags"]) - set(core.inbounds))
        if unknown:
            raise HTTPException(status_code=404, detail={"message": "Unknown inbound tags", "tags": unknown})
    if "outbound_config" in changes and changes["outbound_config"] is not None:
        validated = WarpProfileCreate(
            tag=item.tag, inbound_tags=changes.get("inbound_tags", item.inbound_tags),
            outbound_config=changes["outbound_config"], enabled=changes.get("enabled", item.enabled),
        )
        item.outbound_config = validated.outbound_config
    for key in ("inbound_tags", "enabled"):
        if key in changes and changes[key] is not None:
            setattr(item, key, changes[key])
    from datetime import UTC, datetime
    item.updated_at = datetime.now(UTC)
    await db.commit()
    if node.status == NodeStatus.connected:
        try:
            await node_operator.connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
            await db.refresh(node)
            if node.status != NodeStatus.connected:
                raise RuntimeError(f"Node did not return to connected state: {node.status}")
        except Exception as exc:
            logger.exception("WARP profile update apply failed on node %s; reverting profile %s", node_id, item.tag)
            item.inbound_tags = previous_state["inbound_tags"]
            item.outbound_config = previous_state["outbound_config"]
            item.enabled = previous_state["enabled"]
            item.updated_at = previous_state["updated_at"]
            await db.commit()
            try:
                await node_operator.connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
                await db.refresh(node)
            except Exception:
                logger.exception("WARP update rollback sync also failed for node %s", node_id)
            raise HTTPException(status_code=502, detail="Node rejected the WARP update. The previous profile was restored in the Panel database; verify Node synchronization.") from exc
    return WarpProfileView(
        id=item.id, node_id=item.node_id, tag=item.tag, inbound_tags=item.inbound_tags,
        enabled=item.enabled, updated_at=item.updated_at,
        has_private_key=bool(item.outbound_config.get("settings", {}).get("secretKey")),
    )


@router.delete("/{node_id}/warp/profiles/{profile_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node_warp_profile(
    node_id: int,
    profile_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    item = await db.scalar(
        select(NodeWarpProfile).where(NodeWarpProfile.id == profile_id, NodeWarpProfile.node_id == node_id).with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="WARP profile not found")
    previous_state = {
        "id": item.id,
        "tag": item.tag,
        "inbound_tags": list(item.inbound_tags),
        "outbound_config": item.outbound_config,
        "enabled": item.enabled,
        "updated_at": item.updated_at,
    }
    await db.delete(item)
    await db.commit()
    if node.status == NodeStatus.connected:
        try:
            await node_operator.connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
            await db.refresh(node)
            if node.status != NodeStatus.connected:
                raise RuntimeError(f"Node did not return to connected state: {node.status}")
        except Exception as exc:
            logger.exception("WARP profile deletion apply failed on node %s; restoring profile %s", node_id, previous_state["tag"])
            restored = NodeWarpProfile(
                id=previous_state["id"], node_id=node_id, tag=previous_state["tag"],
                inbound_tags=previous_state["inbound_tags"],
                outbound_config=previous_state["outbound_config"],
                enabled=previous_state["enabled"], updated_at=previous_state["updated_at"],
            )
            db.add(restored)
            await db.commit()
            try:
                await node_operator.connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
                await db.refresh(node)
            except Exception:
                logger.exception("WARP delete rollback sync also failed for node %s", node_id)
            raise HTTPException(status_code=502, detail="Node rejected the WARP deletion. The previous profile was restored in the Panel database; verify Node synchronization.") from exc
    return None


@router.get("/{node_id}/inbounds/policies", response_model=list[NodeInboundPolicyView])
async def get_node_inbound_policies(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "read")),
):
    """Return runtime policy for each inbound in the node's assigned Xray core."""
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    core_id = node.core_config_id or 1
    cores = await core_manager.get_cores({core_id, 1})
    core = cores.get(core_id) or cores.get(1)
    if core is None or getattr(getattr(core, "type", None), "value", None) != "xray":
        raise HTTPException(status_code=409, detail="Inbound policies require an Xray core")
    tags = sorted(set(core.inbounds))
    result = await db.execute(select(NodeInboundPolicy).where(
        NodeInboundPolicy.node_id == node_id, NodeInboundPolicy.inbound_tag.in_(tags)
    ))
    policies = {item.inbound_tag: item for item in result.scalars().all()}
    # Ordinary unlimited inbounds need not have policy rows. Their real usage is
    # still persisted in history, so return that total instead of a fake zero.
    history_result = await db.execute(
        select(
            NodeInboundUsage.inbound_tag,
            func.coalesce(func.sum(NodeInboundUsage.uplink), 0).label("uplink"),
            func.coalesce(func.sum(NodeInboundUsage.downlink), 0).label("downlink"),
        )
        .where(NodeInboundUsage.node_id == node_id, NodeInboundUsage.inbound_tag.in_(tags))
        .group_by(NodeInboundUsage.inbound_tag)
    ) if tags else None
    historical_totals = {
        tag: int(uplink or 0) + int(downlink or 0)
        for tag, uplink, downlink in (history_result.all() if history_result is not None else [])
    }
    return [
        NodeInboundPolicyView(
            inbound_tag=tag,
            enabled=policies[tag].enabled if tag in policies else True,
            quota_bytes=policies[tag].quota_bytes if tag in policies else None,
            usage_coefficient=policies[tag].usage_coefficient if tag in policies else 1.0,
            usage_coefficient_override=policies[tag].usage_coefficient_override if tag in policies else False,
            used_bytes=policies[tag].used_bytes if tag in policies else historical_totals.get(tag, 0),
            quota_reached=policies[tag].quota_reached if tag in policies else False,
            sync_pending=policies[tag].sync_pending if tag in policies else False,
        )
        for tag in tags
    ]


@router.put("/{node_id}/inbounds/policies", response_model=list[NodeInboundPolicyView])
async def update_node_inbound_policies(
    node_id: int,
    payload: NodeInboundPolicyUpdate,
    db: AsyncSession = Depends(get_db),
    admin: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    """Save per-node inbound enablement and real-byte quotas, then apply to Node."""
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    if node is None:
        raise HTTPException(status_code=404, detail="Node not found")
    core_id = node.core_config_id or 1
    cores = await core_manager.get_cores({core_id, 1})
    core = cores.get(core_id) or cores.get(1)
    if core is None or getattr(getattr(core, "type", None), "value", None) != "xray":
        raise HTTPException(status_code=409, detail="Inbound policies require an Xray core")
    if any(
        item.usage_coefficient_override is True and item.usage_coefficient != 1.0
        for item in payload.items
    ) and not _node_supports_scoped_user_stats(node.node_version):
        raise HTTPException(
            status_code=409,
            detail="Per-inbound usage coefficients require Node 0.5.8 or newer. Upgrade and reconnect this Node first.",
        )
    available = set(core.inbounds)
    requested = {item.inbound_tag for item in payload.items}
    unknown = sorted(requested - available)
    if unknown:
        raise HTTPException(status_code=404, detail={"message": "Unknown inbound tags", "tags": unknown})

    existing_result = await db.execute(select(NodeInboundPolicy).where(
        NodeInboundPolicy.node_id == node_id, NodeInboundPolicy.inbound_tag.in_(requested)
    ).with_for_update())
    existing = {item.inbound_tag: item for item in existing_result.scalars().all()}
    from datetime import UTC, datetime
    now = datetime.now(UTC)
    needs_node_sync = False
    for item in payload.items:
        policy = existing.get(item.inbound_tag)
        if policy is None:
            policy = NodeInboundPolicy(node_id=node_id, inbound_tag=item.inbound_tag)
            # Unlimited inbounds have no policy row but already have persisted
            # history; start from that real total instead of resetting to 0 B.
            seeded = (await db.execute(
                select(
                    func.coalesce(func.sum(NodeInboundUsage.uplink), 0)
                    + func.coalesce(func.sum(NodeInboundUsage.downlink), 0)
                ).where(
                    NodeInboundUsage.node_id == node_id,
                    NodeInboundUsage.inbound_tag == item.inbound_tag,
                )
            )).scalar_one()
            policy.used_bytes = int(seeded or 0)
            db.add(policy)
            old_enabled, old_quota, old_reached = True, None, False
        else:
            old_enabled, old_quota, old_reached = policy.enabled, policy.quota_bytes, policy.quota_reached
        if item.reset_usage:
            policy.used_bytes = 0
            policy.usage_fraction = 0.0
        policy.enabled = item.enabled
        policy.quota_bytes = item.quota_bytes
        policy.usage_coefficient = item.usage_coefficient
        policy.usage_coefficient_override = (
            item.usage_coefficient_override
            if item.usage_coefficient_override is not None
            else item.usage_coefficient != 1.0
        )
        policy.quota_reached = policy.quota_bytes is not None and policy.used_bytes >= policy.quota_bytes
        runtime_changed = (
            old_enabled != policy.enabled
            or old_quota != policy.quota_bytes
            or old_reached != policy.quota_reached
            or item.reset_usage
        )
        needs_node_sync = needs_node_sync or runtime_changed or policy.sync_pending
        if runtime_changed:
            policy.sync_pending = True
        policy.updated_at = now
    await db.commit()
    from app.jobs.record_usages import invalidate_inbound_usage_coefficient_cache
    invalidate_inbound_usage_coefficient_cache(node_id)

    # Coefficient-only edits affect Panel accounting and deliberately do not
    # restart Xray. Only runtime enablement/quota changes require a Node apply.
    if needs_node_sync and node.status == NodeStatus.connected:
        try:
            await node_operator.connect_nodes_bulk(db, [node], force_start=True, stop_first=False)
            await db.refresh(node)
            if node.status != NodeStatus.connected:
                raise RuntimeError(f"Node did not return to connected state: {node.status}")
            refreshed = await db.execute(select(NodeInboundPolicy).where(
                NodeInboundPolicy.node_id == node_id, NodeInboundPolicy.inbound_tag.in_(requested)
            ))
            for policy in refreshed.scalars().all():
                policy.sync_pending = False
            await db.commit()
        except Exception:
            logger.exception("Failed to apply inbound policy to node %s", node_id)
            raise HTTPException(status_code=502, detail="Policy saved but Node apply failed; it will be retried")

    return await get_node_inbound_policies(node_id=node_id, db=db, _=admin)


@router.get("/{node_id}/mtproto/proxies")
async def list_node_mtproto_proxies(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    return await mtproto_request(node, "GET", "/mtproto/proxies")


@router.post("/{node_id}/mtproto/secrets")
async def generate_node_mtproto_secret(
    node_id: int,
    payload: MTProtoSecretRequest,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    return await mtproto_request(node, "POST", "/mtproto/secrets", payload.model_dump())


@router.post("/{node_id}/mtproto/proxies/{proxy_id}/test")
async def test_node_mtproto_proxy(
    node_id: int,
    proxy_id: str,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    return await mtproto_request(node, "POST", f"/mtproto/proxies/{proxy_id}/test")


@router.post("/{node_id}/mtproto/proxies", status_code=status.HTTP_201_CREATED)
async def create_node_mtproto_proxy(
    node_id: int,
    payload: MTProtoCreateRequest,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    return await mtproto_request(node, "POST", "/mtproto/proxies", payload.model_dump())


@router.put("/{node_id}/mtproto/proxies/{proxy_id}")
async def update_node_mtproto_proxy(
    node_id: int,
    proxy_id: str,
    payload: MTProtoCreateRequest,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    """Update an existing MTProto proxy while preserving its stable ID."""
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    return await mtproto_request(node, "PUT", f"/mtproto/proxies/{proxy_id}", payload.model_dump())


@router.put("/{node_id}/mtproto/proxies/{proxy_id}/enabled")
async def set_node_mtproto_proxy_enabled(
    node_id: int,
    proxy_id: str,
    payload: MTProtoEnabledRequest,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    return await mtproto_request(node, "PUT", f"/mtproto/proxies/{proxy_id}/enabled", payload.model_dump())


@router.delete("/{node_id}/mtproto/proxies/{proxy_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node_mtproto_proxy(
    node_id: int,
    proxy_id: str,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    await mtproto_request(node, "DELETE", f"/mtproto/proxies/{proxy_id}")
    return None


@router.get("/{node_id}/mtproto/inbounds")
async def list_node_mtproto_inbounds(node_id: int, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "GET", "/mtproto/inbounds")


@router.post("/{node_id}/mtproto/inbounds", status_code=status.HTTP_201_CREATED)
async def create_node_mtproto_inbound(node_id: int, payload: MTProtoInboundRequest, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "POST", "/mtproto/inbounds", payload.model_dump())


@router.get("/{node_id}/mtproto/inbounds/{inbound_id}")
async def get_node_mtproto_inbound(node_id: int, inbound_id: str, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "GET", f"/mtproto/inbounds/{inbound_id}")


@router.put("/{node_id}/mtproto/inbounds/{inbound_id}")
async def update_node_mtproto_inbound(node_id: int, inbound_id: str, payload: MTProtoInboundRequest, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "PUT", f"/mtproto/inbounds/{inbound_id}", payload.model_dump())


@router.delete("/{node_id}/mtproto/inbounds/{inbound_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_node_mtproto_inbound(node_id: int, inbound_id: str, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    await mtproto_request(node, "DELETE", f"/mtproto/inbounds/{inbound_id}")


@router.post("/{node_id}/mtproto/inbounds/{inbound_id}/clients", status_code=status.HTTP_201_CREATED)
async def add_node_mtproto_client(node_id: int, inbound_id: str, payload: MTProtoClientRequest, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "POST", f"/mtproto/inbounds/{inbound_id}/clients", payload.model_dump())


@router.delete("/{node_id}/mtproto/inbounds/{inbound_id}/clients/{client_id}")
async def delete_node_mtproto_client(node_id: int, inbound_id: str, client_id: str, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "DELETE", f"/mtproto/inbounds/{inbound_id}/clients/{client_id}")


@router.put("/{node_id}/mtproto/inbounds/{inbound_id}/clients/{client_id}")
async def update_node_mtproto_client(node_id: int, inbound_id: str, client_id: str, payload: MTProtoClientRequest, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "PUT", f"/mtproto/inbounds/{inbound_id}/clients/{client_id}", payload.model_dump(exclude_none=True))


@router.put("/{node_id}/mtproto/inbounds/{inbound_id}/clients/{client_id}/enabled")
async def set_node_mtproto_client_enabled(node_id: int, inbound_id: str, client_id: str, payload: MTProtoClientEnabledRequest, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "PUT", f"/mtproto/inbounds/{inbound_id}/clients/{client_id}/enabled", payload.model_dump())


@router.get("/{node_id}/system/ssl-certificates")
async def get_node_ssl_certificate_paths(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    """Resolve and validate the certificate paths from the selected Node's own environment."""
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    try:
        return await mtproto_request(node, "GET", "/system/ssl-certificates")
    except HTTPException as exc:
        # An outdated Node has no such endpoint (or cannot answer): take the paths from the panel .env instead.
        if exc.status_code not in (404, 405, 501, 502) and "outdated" not in str(exc.detail).lower():
            raise
        from app.utils.panel_ssl import read_panel_ssl_paths
        from config import server_settings

        cert_file, key_file = read_panel_ssl_paths(server_settings.ssl_certfile, server_settings.ssl_keyfile)
        if not cert_file or not key_file:
            raise HTTPException(
                status_code=409,
                detail="Node is outdated and UVICORN_SSL_CERTFILE / UVICORN_SSL_KEYFILE are not set in the panel .env",
            ) from exc
        return {"certificate_file": cert_file, "key_file": key_file, "valid": True, "source": "panel-env"}


@router.get("/{node_id}/update/status")
async def node_update_status(node_id: int,  db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "GET", "/node/update/status")


@router.get("/{node_id}/mtproto/inbounds/{inbound_id}/stats")
async def get_node_mtproto_inbound_stats(node_id: int, inbound_id: str, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "GET", f"/mtproto/inbounds/{inbound_id}/stats")


@router.post("/{node_id}/mtproto/inbounds/{inbound_id}/clients/{client_id}/reset-quota", status_code=status.HTTP_204_NO_CONTENT)
async def reset_node_mtproto_client_quota(node_id: int, inbound_id: str, client_id: str, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    await mtproto_request(node, "POST", f"/mtproto/inbounds/{inbound_id}/clients/{client_id}/reset-quota", {})


@router.post("/{node_id}/mtproto/inbounds/{inbound_id}/test")
async def test_node_mtproto_inbound(node_id: int, inbound_id: str, db: AsyncSession = Depends(get_db), _: AdminDetails = Depends(require_permission("nodes", "update_core"))):
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request
    return await mtproto_request(node, "POST", f"/mtproto/inbounds/{inbound_id}/test", {})


# ---------------------------------------------------------------------------
# Simple MTProto proxies (one inbound + one client) with volume quota/expiry.
# The Node enforces quota and expiry per client, so a "simple proxy" is an
# inbound that owns exactly one client. Panel only orchestrates and aggregates.
# ---------------------------------------------------------------------------
class MTProtoSimpleProxyRequest(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    listen_host: str = Field(default="0.0.0.0", max_length=255)
    public_host: str = Field(min_length=1, max_length=253)
    port: int = Field(ge=1, le=65535)
    domain: str = Field(min_length=3, max_length=253)
    quota: str | None = Field(default=None, max_length=32, description="e.g. 10GB, 500MB; empty = unlimited")
    expires: str | None = Field(default=None, max_length=64, description="YYYY-MM-DD; empty = never")
    quota_reset: str = Field(default="none", pattern="^(none|monthly)$")
    enabled: bool = True


class MTProtoSimpleProxyLimitsRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=128)
    quota: str | None = Field(default=None, max_length=32)
    expires: str | None = Field(default=None, max_length=64)
    quota_reset: str = Field(default="none", pattern="^(none|monthly)$")


def _mt_links(host: str, port: int, secret: str) -> dict[str, str]:
    from urllib.parse import quote

    query = f"server={quote(host, safe='')}&port={port}&secret={quote(secret, safe='')}"
    return {"tg_url": f"tg://proxy?{query}", "tme_url": f"https://t.me/proxy?{query}"}


def _mt_view(inbound: dict, stats: dict | None) -> dict:
    clients = inbound.get("clients") or []
    client = clients[0] if clients else None
    user_stats = ((stats or {}).get("users") or {}).get(client["id"], {}) if client else {}
    view = {
        "id": inbound["id"],
        "name": inbound.get("name"),
        "listen_host": inbound.get("listen_host"),
        "public_host": inbound.get("public_host"),
        "port": inbound.get("port"),
        "domain": inbound.get("domain"),
        "enabled": bool(inbound.get("enabled")),
        "client": None,
    }
    if client:
        used = user_stats.get("quota_used")
        if used is None:
            used = (user_stats.get("bytes_in") or 0) + (user_stats.get("bytes_out") or 0)
        view["client"] = {
            "id": client["id"],
            "name": client.get("name"),
            "secret": client.get("secret"),
            "enabled": bool(client.get("enabled")),
            "quota": client.get("quota") or None,
            "quota_bytes": user_stats.get("quota"),
            "quota_reset": client.get("quota_reset") or "none",
            "expires": client.get("expires") or None,
            "used_bytes": used or 0,
            "bytes_in": user_stats.get("bytes_in") or 0,
            "bytes_out": user_stats.get("bytes_out") or 0,
            "connections": user_stats.get("connections") or 0,
            "last_seen": user_stats.get("last_seen"),
            **_mt_links(inbound.get("public_host") or "", int(inbound.get("port") or 0), client.get("secret") or ""),
        }
    return view


@router.get("/{node_id}/mtproto/simple-proxies")
async def list_node_mtproto_simple_proxies(
    node_id: int,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    """List inbounds as proxies with quota, expiry, usage and share links."""
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    inbounds = await mtproto_request(node, "GET", "/mtproto/inbounds") or []

    async def one(inbound: dict) -> dict:
        stats = None
        if inbound.get("enabled") and inbound.get("clients"):
            try:
                stats = await mtproto_request(node, "GET", f"/mtproto/inbounds/{inbound['id']}/stats")
            except HTTPException:
                stats = None
        return _mt_view(inbound, stats)

    return await asyncio.gather(*(one(i) for i in inbounds))


@router.post("/{node_id}/mtproto/simple-proxies", status_code=status.HTTP_201_CREATED)
async def create_node_mtproto_simple_proxy(
    node_id: int,
    payload: MTProtoSimpleProxyRequest,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    """Create inbound + its single client (with quota/expiry) and start it; rolls back on failure."""
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    inbound = await mtproto_request(
        node,
        "POST",
        "/mtproto/inbounds",
        {
            "name": payload.name,
            "listen_host": payload.listen_host,
            "public_host": payload.public_host,
            "port": payload.port,
            "domain": payload.domain,
            "enabled": False,
        },
    )
    try:
        result = await mtproto_request(
            node,
            "POST",
            f"/mtproto/inbounds/{inbound['id']}/clients",
            {
                "name": payload.name,
                "enabled": payload.enabled,
                "quota": payload.quota or None,
                "expires": payload.expires or None,
                "quota_reset": payload.quota_reset,
            },
        )
    except Exception:
        try:
            await mtproto_request(node, "DELETE", f"/mtproto/inbounds/{inbound['id']}")
        except Exception:
            pass
        raise
    return _mt_view(result if isinstance(result, dict) and result.get("clients") else {**inbound, "clients": []}, None)


@router.put("/{node_id}/mtproto/simple-proxies/{inbound_id}/limits")
async def update_node_mtproto_simple_proxy_limits(
    node_id: int,
    inbound_id: str,
    payload: MTProtoSimpleProxyLimitsRequest,
    db: AsyncSession = Depends(get_db),
    _: AdminDetails = Depends(require_permission("nodes", "update_core")),
):
    """Change quota / expiry / name of the proxy's client. Empty quota or expires = unlimited / never."""
    node = await node_operator.get_validated_node(db, node_id, load_usage_logs=False)
    from app.node.mtproto import mtproto_request

    inbound = await mtproto_request(node, "GET", f"/mtproto/inbounds/{inbound_id}")
    clients = inbound.get("clients") or []
    if not clients:
        raise HTTPException(status_code=409, detail="This proxy has no client; delete and recreate it")
    client = clients[0]
    await mtproto_request(
        node,
        "PUT",
        f"/mtproto/inbounds/{inbound_id}/clients/{client['id']}",
        {
            "name": payload.name or client.get("name"),
            "secret": client.get("secret"),
            "enabled": bool(client.get("enabled")),
            "quota": payload.quota or "",
            "expires": payload.expires or "",
            "quota_reset": payload.quota_reset,
        },
    )
    fresh = await mtproto_request(node, "GET", f"/mtproto/inbounds/{inbound_id}")
    return _mt_view(fresh, None)
