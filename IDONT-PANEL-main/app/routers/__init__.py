from fastapi import APIRouter

from . import (
    admin,
    admin_role,
    api_key,
    client_template,
    core,
    core_providers,
    group,
    home,
    host,
    external_resource,
    finance,
    hwid,
    node,
    network,
    mtproto_tunnel,
    operator_mtproto,
    passkey,
    release_080,
    settings,
    setup,
    subscription,
    subscription_templates,
    suboperators,
    system,
    user,
    user_template,
)

api_router = APIRouter()

routers = [
    home.router,
    admin.router,
    api_key.router,
    admin_role.router,
    setup.router,
    system.router,
    settings.router,
    group.router,
    core.router,
    core_providers.router,
    client_template.router,
    # Must precede host.router: GET /api/host/health would otherwise match /api/host/{host_id}.
    release_080.router,
    host.router,
    external_resource.router,
    finance.router,
    node.router,
    network.router,
    mtproto_tunnel.router,
    operator_mtproto.router,
    user.router,
    subscription.router,
    subscription_templates.router,
    suboperators.router,
    user_template.router,
    hwid.router,
    passkey.router,
]

for router in routers:
    api_router.include_router(router)

__all__ = ["api_router"]
