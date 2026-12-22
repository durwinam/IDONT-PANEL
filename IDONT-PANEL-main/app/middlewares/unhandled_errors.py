import json

from app.utils.logger import get_logger

logger = get_logger("errors")


class UnhandledErrorMiddleware:
    """Turn unexpected exceptions into a JSON 500 that still passes through CORSMiddleware.

    Starlette's outermost ServerErrorMiddleware builds the 500 *outside* CORS, so the response has no
    CORS headers and the browser reports "<no response> Failed to fetch" instead of the real error.
    Added before CORS (innermost), this keeps the headers, logs the traceback and shows the error type.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        started = False

        async def tracked_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, receive, tracked_send)
        except Exception as exc:  # noqa: BLE001 - last line of defence for HTTP requests
            logger.exception("Unhandled error on %s %s", scope.get("method"), scope.get("path"))
            if started:
                raise
            body = json.dumps({"detail": f"Internal server error ({type(exc).__name__}). See the panel logs."}).encode()
            await send({"type": "http.response.start", "status": 500,
                        "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
            await send({"type": "http.response.body", "body": body})
