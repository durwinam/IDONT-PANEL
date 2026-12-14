import os

from app.version import __version__

# Lightweight mode: the in-container CLI (pasarguard-cli.py) sets this flag so that
# short commands such as `generate-temp-key` do not have to import the whole FastAPI
# application (app factory, NATS, scheduler, core manager, subscription, ...) just to
# touch the database. The panel server never sets it, so its behaviour is unchanged.
if os.environ.get("IDONTPANEL_LIGHT_CLI") == "1":
    __all__ = ["__version__"]
else:
    from app.app_factory import create_app
    from app.lifecycle import lifespan, on_shutdown, on_startup
    from app.scheduler import scheduler

    __all__ = [
        "__version__",
        "create_app",
        "lifespan",
        "on_shutdown",
        "on_startup",
        "scheduler",
    ]
