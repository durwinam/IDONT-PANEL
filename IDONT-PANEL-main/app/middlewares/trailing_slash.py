class ApiTrailingSlashMiddleware:
    """Accept /api/.../ for every /api route (bots/clients often POST to /api/admin/token/).

    Starlette would 307-redirect, and behind a reverse proxy with a custom path the redirected
    POST ends up as HTTP 405. Rewriting the path avoids the redirect completely."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            path = scope.get("path", "")
            if len(path) > 1 and path.endswith("/") and "/api/" in path + "/":
                new = path.rstrip("/")
                scope = dict(scope)
                scope["path"] = new
                if scope.get("raw_path"):
                    scope["raw_path"] = scope["raw_path"].rstrip(b"/")
        await self.app(scope, receive, send)
