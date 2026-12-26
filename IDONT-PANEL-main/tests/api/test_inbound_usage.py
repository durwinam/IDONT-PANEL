from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import delete

from app.db.crud.node import get_nodes_inbound_usage
from app.db.models import Node, NodeInboundUsage
from app.models.stats import Period
from tests.api import TestSession


@pytest.mark.asyncio
async def test_inbound_usage_history_is_grouped_by_tag_and_scoped_to_node():
    suffix = uuid4().hex[:8]
    start = datetime(2034, 1, 1, tzinfo=UTC)
    end = start + timedelta(days=2)
    async with TestSession() as session:
        nodes = [
            Node(
                name=f"inbound_usage_node_{index}_{suffix}",
                address="127.0.0.1",
                port=8080,
                api_port=62051,
                server_ca="ca",
                api_key="key",
                core_config_id=None,
            )
            for index in range(2)
        ]
        session.add_all(nodes)
        await session.flush()
        session.add_all(
            [
                NodeInboundUsage(
                    created_at=start + timedelta(hours=1),
                    node_id=nodes[0].id,
                    inbound_tag="vless-main",
                    uplink=100,
                    downlink=200,
                ),
                NodeInboundUsage(
                    created_at=start + timedelta(hours=2),
                    node_id=nodes[0].id,
                    inbound_tag="vless-main",
                    uplink=300,
                    downlink=400,
                ),
                NodeInboundUsage(
                    created_at=start + timedelta(hours=1),
                    node_id=nodes[0].id,
                    inbound_tag="vmess-edge",
                    uplink=10,
                    downlink=20,
                ),
                NodeInboundUsage(
                    created_at=start + timedelta(hours=1),
                    node_id=nodes[1].id,
                    inbound_tag="vless-main",
                    uplink=1_000,
                    downlink=2_000,
                ),
            ]
        )
        await session.commit()
        node_id = nodes[0].id
        node_ids = [node.id for node in nodes]

    try:
        async with TestSession() as session:
            scoped = await get_nodes_inbound_usage(session, start, end, Period.day, node_id=node_id)
            all_nodes = await get_nodes_inbound_usage(session, start, end, Period.day)

        assert {tag for tag in scoped.stats} == {"vless-main", "vmess-edge"}
        scoped_main = scoped.stats["vless-main"]
        assert sum(point.uplink for point in scoped_main) == 400
        assert sum(point.downlink for point in scoped_main) == 600
        assert sum(point.uplink for point in all_nodes.stats["vless-main"]) == 1_400
        assert sum(point.downlink for point in all_nodes.stats["vless-main"]) == 2_600
    finally:
        async with TestSession() as session:
            await session.execute(delete(NodeInboundUsage).where(NodeInboundUsage.node_id.in_(node_ids)))
            await session.execute(delete(Node).where(Node.id.in_(node_ids)))
            await session.commit()
