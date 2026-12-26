"""The MCP server: the panel for Claude Code, Codex, Cursor and any other agent.

    POST /api/mcp        Authorization: Bearer gck_…

Streamable HTTP with no session and no stream: every request stands alone and gets one JSON
answer, so any worker of the server may take it. Two generations of the protocol speak here:
the ones that open with `initialize` (2025-03-26 to 2025-11-25), and 2026-07-28, where each
request carries its own version and there is `server/discover` instead.

Only a key opens it, never the panel's cookie, so a web page cannot use a signed-in coach's
browser to get in. What a tool may do is decided by its route (app/api/tools.py).
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from app import __version__
from app.api import tools
from app.api.tools import Side, Tool
from app.api.web_deps import Actor, bearer, key_actor
from app.copy import api_texts as T
from app.core import clock
from app.core.config import get_settings
from app.core.jalali import format_jalali
from app.db.session import session_scope
from app.models import Person
from app.services import schedule, web_auth

router = APIRouter(tags=["mcp"], include_in_schema=False)

MODERN = "2026-07-28"
LEGACY = ("2025-11-25", "2025-06-18", "2025-03-26")
_META = "io.modelcontextprotocol/"
_LIST_TTL = 5 * 60 * 1000  # milliseconds: the list only changes with an update of the panel

_PARSE, _INVALID, _NO_METHOD, _BAD_PARAMS = -32700, -32600, -32601, -32602
_HEADER_MISMATCH, _BAD_VERSION = -32020, -32022

# Not deletions, yet nothing takes them back: a client should ask before it runs one.
_NO_WAY_BACK = frozenset({
    "student_message", "payment_record", "expense_record", "course_renew", "workout_send",
    "nutrition_send", "tools_run",
})

_ARGUMENTS = {"type": "object", "additionalProperties": True}
_NAME = {"type": "string", "description": "the operation's name, from tools_find"}
_RUN_SCHEMA = {
    "type": "object", "properties": {"name": _NAME, "arguments": _ARGUMENTS},
    "required": ["name"], "additionalProperties": False,
}
_FIND_SCHEMA = {
    "type": "object", "properties": {"query": {"type": "string", "minLength": 1}},
    "required": ["query"], "additionalProperties": False,
}


@dataclass(frozen=True)
class Caller:
    actor: Actor
    name: str
    side: Side


class RpcError(Exception):
    def __init__(self, code: int, message: str, status: int = 200, data: Any = None) -> None:
        super().__init__(message)
        self.code, self.message, self.status, self.data = code, message, status, data


# --- what it can do ---


def _entry(name: str, title: str, about: str, schema: dict, effect: str) -> dict:
    return {
        "name": name, "title": title, "description": about, "inputSchema": schema,
        "annotations": {
            "title": title, "readOnlyHint": effect == "read",
            "destructiveHint": effect == "delete" or (effect == "write" and name in _NO_WAY_BACK),
            "openWorldHint": False,
        },
    }


def _allowed(tool: Tool, caller: Caller) -> bool:
    return tool.effect == "read" or caller.actor.can_write


def _listed(caller: Caller) -> list[dict]:
    listed = [
        _entry(t.name, t.title, f"{t.title}. {t.description}", t.input_schema, t.effect)
        for t in tools.catalog(caller.side) if t.core and _allowed(t, caller)
    ]
    listed.append(_entry("tools_find", T.FIND_TITLE, T.FIND_ABOUT, _FIND_SCHEMA, "read"))
    listed.append(_entry(
        "tools_run", T.RUN_TITLE, T.RUN_ABOUT, _RUN_SCHEMA,
        "write" if caller.actor.can_write else "read",
    ))
    if caller.actor.can_write:
        listed.append(
            _entry("tools_delete", T.DELETE_TITLE, T.DELETE_ABOUT, _RUN_SCHEMA, "delete")
        )
    return listed


def _found(query: str, caller: Caller) -> str:
    found = [t for t in tools.search(query, caller.side) if _allowed(t, caller)]
    if not found:
        return T.NOTHING_FOUND
    return json.dumps([
        {"name": t.name, "title": t.title, "description": t.description, "effect": t.effect,
         "input_schema": t.input_schema}
        for t in found
    ], ensure_ascii=False, separators=(",", ":"))


def _call(name: str, arguments: dict, caller: Caller) -> tools.Result:
    if name == "tools_find":
        return tools.Result(True, _found(str(arguments.get("query") or ""), caller))
    if name in ("tools_run", "tools_delete"):
        wanted, given = str(arguments.get("name") or ""), arguments.get("arguments") or {}
        if not isinstance(given, dict):
            return tools.Result(False, T.BAD_ARGUMENTS.format(errors="arguments: object"))
        tool = tools.get(wanted, caller.side)
        if tool is not None and (tool.effect == "delete") != (name == "tools_delete"):
            words = T.USE_DELETE if tool.effect == "delete" else T.USE_RUN
            return tools.Result(False, words.format(name=wanted))
        return tools.run(wanted, given, caller.actor, caller.side)
    if tools.get(name, caller.side) is None:
        raise RpcError(_BAD_PARAMS, f"Unknown tool: {name}")
    return tools.run(name, arguments, caller.actor, caller.side)


def _instructions(caller: Caller) -> str:
    today, coach = clock.today(), caller.side == "coach"
    return T.MCP_INSTRUCTIONS.format(
        rules=T.RULES, recipes=T.RECIPES if coach else "- me_home first; the rest follows from it.",
        weekday=schedule.weekday_name(today), jalali=format_jalali(today), iso=today.isoformat(),
        person=caller.name,
        rights=f"{T.ACTS_COACH if coach else T.ACTS_STUDENT}"
               f" {T.CAN_WRITE if caller.actor.can_write else T.CAN_READ}",
    )


# --- the protocol ---

_SERVER = {"name": "gymcore", "title": "GymCore", "version": __version__}
_CAN = {"tools": {"listChanged": False}}


def _answer(method: str, params: dict, caller: Caller, modern: bool) -> dict:
    if method == "initialize" and not modern:
        asked = params.get("protocolVersion")
        return {
            "protocolVersion": asked if asked in LEGACY else LEGACY[0], "capabilities": _CAN,
            "serverInfo": _SERVER, "instructions": _instructions(caller),
        }
    if method == "server/discover" and modern:
        return {
            "supportedVersions": [MODERN, *LEGACY], "capabilities": _CAN,
            "instructions": _instructions(caller), "ttlMs": _LIST_TTL, "cacheScope": "private",
        }
    if method == "ping" and not modern:
        return {}
    if method == "tools/list":
        listed: dict[str, Any] = {"tools": _listed(caller)}
        return listed | ({"ttlMs": _LIST_TTL, "cacheScope": "private"} if modern else {})
    if method == "tools/call":
        name, arguments = params.get("name"), params.get("arguments") or {}
        if not isinstance(name, str) or not isinstance(arguments, dict):
            raise RpcError(_BAD_PARAMS, "name and arguments are needed")
        done = _call(name, arguments, caller)
        return {"content": [{"type": "text", "text": done.text}], "isError": not done.ok}
    raise RpcError(_NO_METHOD, f"Method not found: {method}", 404 if modern else 200)


def _plain(value: str | None) -> str | None:
    """A header as it was meant: names outside ASCII travel as =?base64?…?=."""
    if value and value.startswith("=?base64?") and value.endswith("?="):
        try:
            return base64.b64decode(value[9:-2], validate=True).decode()
        except ValueError:
            return None
    return value


def _check_modern(request: Request, method: str, params: dict) -> None:
    """2026-07-28 says the same thing in the headers and the body; a proxy in between may have
    acted on the headers, so the two must agree."""
    meta = params.get("_meta")
    version = meta.get(f"{_META}protocolVersion") if isinstance(meta, dict) else None
    header = request.headers.get("mcp-protocol-version")
    if version != header:
        raise RpcError(_HEADER_MISMATCH, "MCP-Protocol-Version does not match the body", 400)
    if version != MODERN:
        raise RpcError(
            _BAD_VERSION, "Unsupported protocol version", 400,
            {"supported": [MODERN, *LEGACY], "requested": version},
        )
    if _plain(request.headers.get("mcp-method")) != method:
        raise RpcError(_HEADER_MISMATCH, "Mcp-Method does not match the body", 400)
    if method == "tools/call" and _plain(request.headers.get("mcp-name")) != params.get("name"):
        raise RpcError(_HEADER_MISMATCH, "Mcp-Name does not match the body", 400)


def _is_modern(request: Request, params: dict) -> bool:
    meta = params.get("_meta")
    named = isinstance(meta, dict) and f"{_META}protocolVersion" in meta
    header = request.headers.get("mcp-protocol-version")
    return named or (header is not None and header not in LEGACY and header >= MODERN)


def _error(call_id: object, error: RpcError) -> tuple[int, dict]:
    body: dict[str, Any] = {"code": error.code, "message": error.message}
    if error.data is not None:
        body["data"] = error.data
    return error.status, {"jsonrpc": "2.0", "id": call_id, "error": body}


def _one(request: Request, message: Any, caller: Caller) -> tuple[int, dict | None]:
    """One message in, its HTTP status and its answer out; a notification has no answer."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return _error(None, RpcError(_INVALID, "Invalid request", 400))
    call_id, method = message.get("id"), message.get("method")
    if method is None:  # an answer to something this server never asks
        return 202, None
    params = message.get("params") or {}
    if not isinstance(method, str) or not isinstance(params, dict):
        return _error(call_id, RpcError(_INVALID, "Invalid request", 400))
    if "id" not in message:
        return 202, None
    try:
        modern = _is_modern(request, params)
        if modern:
            _check_modern(request, method, params)
        result = _answer(method, params, caller, modern)
    except RpcError as error:
        return _error(call_id, error)
    if modern:
        result = {"resultType": "complete", **result, "_meta": {f"{_META}serverInfo": _SERVER}}
    return 200, {"jsonrpc": "2.0", "id": call_id, "result": result}


def _caller(request: Request) -> Caller:
    with session_scope() as db:
        actor = key_actor(db, bearer(request) or "")
        coach = web_auth.is_admin(db, actor.person_id, actor.telegram_user_id)
        person = db.get(Person, actor.person_id)
        return Caller(actor, person.name, "coach" if coach else "student")


def _check_origin(request: Request) -> None:
    """A browser names the page that asks. Another site's page has no business here."""
    origin = urlsplit(request.headers.get("origin", ""))
    if origin.scheme not in ("http", "https"):
        return
    ours = {request.headers.get("host"), urlsplit(get_settings().app_base_url).netloc}
    if origin.netloc not in ours:
        raise HTTPException(status_code=403, detail=T.PEOPLE_ONLY)


@router.post("/api/mcp")
async def mcp(request: Request) -> Response:
    _check_origin(request)
    caller = await run_in_threadpool(_caller, request)
    try:
        body = json.loads(await request.body())
    except ValueError:
        status, answer = _error(None, RpcError(_PARSE, "Parse error", 400))
        return JSONResponse(answer, status_code=status)
    if isinstance(body, list):  # 2025-03-26 could send several at once
        done = [await run_in_threadpool(_one, request, message, caller) for message in body[:50]]
        answers = [answer for _, answer in done if answer is not None]
        return JSONResponse(answers) if answers else Response(status_code=202)
    status, answer = await run_in_threadpool(_one, request, body, caller)
    return Response(status_code=status) if answer is None else JSONResponse(answer, status)


@router.api_route("/api/mcp", methods=["GET", "DELETE"])
def no_stream() -> Response:
    """There is no stream to listen to and no session to end."""
    return Response(status_code=405, headers={"Allow": "POST"})
