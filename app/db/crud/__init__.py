import os

# Lightweight mode (see app/__init__.py): skip eager loading of every CRUD module so the
# CLI only imports the module it actually needs (for example app.db.crud.temp_key).
if os.environ.get("IDONTPANEL_LIGHT_CLI") == "1":
    __all__: list[str] = []
else:
    from .admin import get_admin
    from .client_template import get_client_template_by_id
    from .core import get_core_config_by_id
    from .group import get_group_by_id
    from .host import get_host_by_id
    from .node import get_node_by_id
    from .user import get_user
    from .user_template import get_user_template

    __all__ = [
        "get_admin",
        "get_client_template_by_id",
        "get_core_config_by_id",
        "get_group_by_id",
        "get_host_by_id",
        "get_node_by_id",
        "get_user",
        "get_user_template",
    ]
