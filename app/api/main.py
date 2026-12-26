"""GymCore internal FastAPI service.

This is NOT a user-facing dashboard — the entire product is the Telegram/Bale
bots. It exposes only:
  - liveness/readiness probes for orchestration
  - a small brand-styled status page at `/`
  - optional webhook receivers (used only when a bot runs in webhook mode;
    long polling is the default and needs none of this)

Bind loopback by default (APP_HOST=127.0.0.1); front with your own reverse proxy
only if you deliberately enable webhook mode.
"""

from __future__ import annotations

import hmac
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool

from app import __version__
from app.api import (
    mcp,
    web_admin,
    web_api_keys,
    web_assistant,
    web_avatar,
    web_banners,
    web_body,
    web_brand,
    web_calendar,
    web_calories,
    web_catalog,
    web_chat,
    web_check_ins,
    web_coach,
    web_coach_page,
    web_config,
    web_crm,
    web_exits,
    web_gateway,
    web_group_classes,
    web_growth,
    web_habits,
    web_insights,
    web_manage,
    web_nutrition,
    web_onboarding,
    web_payments,
    web_period,
    web_platform,
    web_programs,
    web_progress,
    web_reports,
    web_selling,
    web_sheet,
    web_site,
    web_sms,
    web_student,
    web_system,
    web_training,
    web_waiting,
    web_workouts,
)
from app.api import web as web_api
from app.api.workspaces import WorkspaceMiddleware
from app.core import tenancy
from app.core.config import DEFAULT_SECRET, base_settings, get_settings
from app.core.exceptions import (
    AuthError,
    ConflictError,
    DomainError,
    NotFoundError,
    UnavailableError,
    ValidationError,
)
from app.core.logging import setup_logging
from app.db.init import init_dev_schema
from app.db.session import engine, session_scope
from app.models import Platform
from app.services import bootstrap

_PLATFORMS = {"telegram": Platform.TELEGRAM, "bale": Platform.BALE}
_dispatchers: dict[tuple, object] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    setup_logging()
    base_settings().upload_dir.mkdir(parents=True, exist_ok=True)
    init_dev_schema()
    with tenancy.use(tenancy.main()), session_scope() as db:
        bootstrap.seed_all(db)
    yield


app = FastAPI(
    title="GymCore", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None,
    openapi_url=None,  # /api/openapi.json, for whoever is signed in or has a key
)
app.add_middleware(WorkspaceMiddleware)
app.include_router(web_platform.owner)
app.include_router(web_platform.coach)
app.include_router(web_platform.public)
app.include_router(web_api.router)
app.include_router(web_student.router)
app.include_router(web_admin.router)
app.include_router(web_coach.router)
app.include_router(web_assistant.admin)
app.include_router(web_assistant.student)
app.include_router(web_assistant.meals_admin)
app.include_router(web_manage.router)
app.include_router(web_crm.router)
app.include_router(web_config.router)
app.include_router(web_growth.admin)
app.include_router(web_growth.student)
app.include_router(web_check_ins.admin)
app.include_router(web_check_ins.student)
app.include_router(web_period.router)
app.include_router(web_programs.router)
app.include_router(web_reports.router)
app.include_router(web_insights.router)
app.include_router(web_exits.admin)
app.include_router(web_exits.student)
app.include_router(web_sheet.router)
app.include_router(web_avatar.router)
app.include_router(web_workouts.admin)
app.include_router(web_workouts.public)
app.include_router(web_training.admin)
app.include_router(web_training.student)
app.include_router(web_chat.admin)
app.include_router(web_chat.student)
app.include_router(web_habits.admin)
app.include_router(web_habits.student)
app.include_router(web_onboarding.admin)
app.include_router(web_onboarding.student)
app.include_router(web_group_classes.admin)
app.include_router(web_group_classes.student)
app.include_router(web_waiting.admin)
app.include_router(web_waiting.student)
app.include_router(web_body.admin)
app.include_router(web_nutrition.router)
app.include_router(web_nutrition.public)
app.include_router(web_body.student)
app.include_router(web_progress.admin)
app.include_router(web_progress.student)
app.include_router(web_calories.router)
app.include_router(web_catalog.site)
app.include_router(web_catalog.admin)
app.include_router(web_catalog.student)
app.include_router(web_site.site)
app.include_router(web_site.admin)
app.include_router(web_site.student)
app.include_router(web_payments.admin)
app.include_router(web_payments.student)
app.include_router(web_gateway.public)
app.include_router(web_gateway.student)
app.include_router(web_gateway.admin)
app.include_router(web_coach_page.public)
app.include_router(web_coach_page.admin)
app.include_router(web_coach_page.student)
app.include_router(web_selling.router)
app.include_router(web_sms.admin)
app.include_router(web_sms.student)
app.include_router(web_banners.public)
app.include_router(web_banners.admin)
app.include_router(web_brand.public)
app.include_router(web_brand.admin)
app.include_router(web_system.router)
app.include_router(web_calendar.router)
app.include_router(web_api_keys.admin)
app.include_router(web_api_keys.docs)
app.include_router(mcp.router)

_DOMAIN_STATUS = {
    NotFoundError: 404, ValidationError: 422, ConflictError: 409, AuthError: 403,
    UnavailableError: 503,
}


@app.exception_handler(DomainError)
async def domain_error(_: Request, exc: DomainError) -> JSONResponse:
    """A rule the services enforce, reported as the HTTP error that fits it."""
    status = next((code for kind, code in _DOMAIN_STATUS.items() if isinstance(exc, kind)), 400)
    return JSONResponse(status_code=status, content={"detail": str(exc)})


_STATUS_PAGE = """<!doctype html><html lang="fa" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>GymCore</title><style>
:root{{--green:#B2F828;--black:#000;--white:#fff}}
*{{margin:0;box-sizing:border-box}}
body{{background:var(--black);color:var(--white);font-family:system-ui,sans-serif;
min-height:100vh;display:grid;place-items:center;text-align:center}}
.card{{padding:2.5rem 3rem;border:1px solid #222;border-radius:16px}}
h1{{color:var(--green);font-size:2rem;letter-spacing:.5px}}
.dot{{color:var(--green)}} .v{{opacity:.6;margin-top:.75rem;font-size:.85rem}}
p{{margin-top:.5rem}}
</style></head><body><div class="card">
<h1>GymCore</h1>
<p><span class="dot">●</span> سرویس فعال است</p>
<p class="v">v{version} — <a href="https://nyxon.tech" style="color:inherit">Nyxon</a></p>
</div></body></html>"""


@app.get("/", include_in_schema=False)
def status_page() -> HTMLResponse:
    return HTMLResponse(_STATUS_PAGE.format(version=__version__))


@app.get("/health", tags=["health"])
def health() -> dict:
    """Liveness — the process is up. Does not touch the database."""
    return {"status": "ok", "version": __version__}


@app.get("/health/ready", tags=["health"])
def readiness():
    """Readiness — verifies the database is reachable (503 when it is not)."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return {"status": "ready", "version": __version__}


def _get_dispatcher(platform: Platform):
    """Lazily build and cache a dispatcher for webhook delivery."""
    from app.bots.common.client import build_client, token_of
    from app.bots.common.context import make_context
    from app.bots.common.router import Dispatcher

    mine = tenancy.key(platform, token_of(platform))
    if mine not in _dispatchers:
        client = build_client(platform)
        if client is None:
            return None
        _dispatchers[mine] = Dispatcher(make_context(client))
    return _dispatchers[mine]


@app.post("/webhook/{platform}/{secret}", include_in_schema=False)
async def webhook(platform: str, secret: str, request: Request):
    """Optional webhook receiver. The `secret` path segment must equal SECRET_KEY.

    Enabled only when a bot is configured for webhook mode; polling needs none of
    this. Telegram's `X-Telegram-Bot-Api-Secret-Token` header is also accepted.
    """
    settings = get_settings()
    header_secret = request.headers.get("x-telegram-bot-api-secret-token", "")
    expected = settings.secret_key.encode()
    # A panel whose SECRET_KEY was never set has no webhook: anyone could guess the default.
    if settings.secret_key in ("", DEFAULT_SECRET) or not any(
        hmac.compare_digest(given.encode(), expected) for given in (secret, header_secret)
    ):
        return JSONResponse(status_code=403, content={"detail": "forbidden"})
    resolved = _PLATFORMS.get(platform.lower())
    if resolved is None:
        return JSONResponse(status_code=404, content={"detail": "unknown platform"})
    dispatcher = _get_dispatcher(resolved)
    if dispatcher is None:
        return JSONResponse(status_code=503, content={"detail": "platform not configured"})
    update = await request.json()
    # Handler does blocking Bot API I/O — run off the event loop.
    await run_in_threadpool(dispatcher.handle_update, update)
    return {"ok": True}
