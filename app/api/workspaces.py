"""The address of a request decides whose panel it is, before anything else runs.

Nothing in the request can choose another coach: not a header, a cookie or an id. A session
belongs to the database it was made in, so a cookie carried to another address opens nothing.
"""

from __future__ import annotations

from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.responses import JSONResponse

from app.api.web_deps import ACTOR
from app.copy import platform_texts as T
from app.core import tenancy
from app.platform import registry


class WorkspaceMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send) -> None:
        # A tool the assistant or MCP runs (api/tools.py) stays with the coach it was asked by.
        inside = ACTOR in scope and tenancy.peek() is not None
        if scope["type"] != "http" or not tenancy.is_multi() or inside:
            await self.app(scope, receive, send)
            return
        workspace = None
        if not scope["path"].startswith("/health"):  # asked by the server itself, about itself
            host = Headers(scope=scope).get("host", "")
            workspace = await run_in_threadpool(registry.by_host, host)
            refused = None
            if workspace is None:
                refused = JSONResponse({"detail": T.NO_PANEL}, 404)
            elif workspace.access == tenancy.SUSPENDED:
                refused = JSONResponse({"detail": T.SUSPENDED}, 403)
            if refused is not None:
                await refused(scope, receive, send)
                return
        with tenancy.use(workspace or tenancy.main()):
            await self.app(scope, receive, send)
