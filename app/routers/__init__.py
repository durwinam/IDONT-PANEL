from fastapi import APIRouter

from . import (
    admin,
    admin_role,
    api_key,
    client_template,
    core,
    group,
    home,
    host,
    external_resource,
    hwid,
    node,
    network,
    operator_mtproto,
    passkey,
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
    client_template.router,
    host.router,
    external_resource.router,
    node.router,
    network.router,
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
