"""Every operation of the API as a tool an agent can call: the one list behind the MCP server
and the panel's assistant.

Nothing is repeated here. The list is read from the FastAPI routes, and running a tool sends the
request through the real route in this same process, as a given person, so the access checks,
validation and services are the panel's own. A new route is a tool by itself as soon as it has
an `operation_id` and either a line in `copy/api_texts.py` or its own `summary` and docstring.
"""

from __future__ import annotations

import asyncio
import json
import logging
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any, Literal
from urllib.parse import quote

import httpx

from app.api.web_deps import ACTOR, Actor, only_reads, people_only
from app.copy import api_texts as T

log = logging.getLogger(__name__)

Side = Literal["coach", "student"]
Effect = Literal["read", "write", "delete"]

_PREFIX = {"coach": "/api/admin/", "student": "/api/me/"}
# Useful on both sides, though they live under neither.
_SHARED = {"/api/calendar", "/api/auth/me", "/api/avatars", "/api/brand"}
MAX_CHARS = 60_000
_TIMEOUT = 55.0  # nginx gives a request 60 seconds

# The everyday ones, listed to a model at once; it finds the rest with a search.
CORE = frozenset({
    "calendar", "admin_dashboard", "admin_students", "student_create", "admin_student",
    "student_update", "student_message", "note_add",
    "admin_course", "course_create", "course_create_term", "course_renew", "classes_list",
    "timetable_week", "attendance_day", "attendance_record", "attendance_move",
    "payments_list", "payment_record", "payments_owing", "deposits_waiting", "finance_period",
    "expense_record", "followups_due", "followup_add", "renewals_list", "leads_list",
    "lead_create",
    "workouts_list", "workout_create", "workout_get", "workout_save", "workout_send",
    "exercises_list", "records_list", "body_get", "measurement_add",
    "nutrition_preview", "nutrition_rules", "nutrition_list", "nutrition_save", "nutrition_get",
    "nutrition_week", "nutrition_week_fit", "nutrition_send", "foods_list", "food_create",
    "food_lookup",
})

# Their answers hold what students or strangers typed. An agent that has read one treats it as
# data, and a careful one asks its person before it changes anything next.
OUTSIDE_WORDS = frozenset({
    "admin_dashboard", "admin_student", "admin_students", "notes_list", "followups_due",
    "followups_list", "leads_list", "site_list", "site_get", "deposits_waiting",
    "deposits_reviewed", "payments_list", "body_get", "workout_get", "nutrition_get",
    "student_meals", "weekly_check_ins_board", "student_weekly_check_ins",
    "weekly_check_in_reply", "student_progress", "analysis_write", "exits_summary",
    "student_trainings", "student_habits",
})


@dataclass(frozen=True)
class Tool:
    name: str
    title: str
    description: str
    input_schema: dict[str, Any]
    effect: Effect
    core: bool
    method: str = field(repr=False)
    path: str = field(repr=False)
    path_names: frozenset[str] = field(repr=False)
    query_names: frozenset[str] = field(repr=False)


@dataclass(frozen=True)
class Result:
    ok: bool
    text: str  # JSON as the API answers it, or why it was refused, in Persian


# --- the list ---


def _schema(node: Any, models: dict) -> Any:
    """A schema on its own: references filled in, and without the generated titles."""
    if isinstance(node, list):
        return [_schema(one, models) for one in node]
    if not isinstance(node, dict):
        return node
    if "$ref" in node:
        rest = {key: value for key, value in node.items() if key != "$ref"}
        return _schema({**models[node["$ref"].rsplit("/", 1)[-1]], **rest}, models)
    made = {}
    for key, value in node.items():
        if key == "title":
            continue
        if key == "properties":  # its keys are field names, and one may well be «title»
            made[key] = {name: _schema(one, models) for name, one in value.items()}
        elif key in ("default", "enum", "required", "const"):
            made[key] = value
        else:
            made[key] = _schema(value, models)
    return made


def _body(operation: dict, models: dict) -> dict | None:
    """The JSON body's object schema; an optional body is the object or null."""
    content = operation.get("requestBody", {}).get("content", {})
    if "application/json" not in content:
        return None
    schema = _schema(content["application/json"]["schema"], models)
    for option in schema.get("anyOf", []):
        if option.get("type") == "object":
            return {**option, "required": []}
    return schema


def _callable(operation: dict) -> bool:
    """JSON in and JSON out: no uploads, and no pictures or PDFs (a route that answers with a
    raw Response has no schema)."""
    if "multipart/form-data" in operation.get("requestBody", {}).get("content", {}):
        return False
    for status, answer in operation["responses"].items():
        if status.startswith("2") and answer.get("content"):
            return bool(answer["content"].get("application/json", {}).get("schema"))
    return True


def words(operation: dict) -> tuple[str, str]:
    """The Persian title and the description of one operation of the OpenAPI document."""
    name = operation["operationId"]
    own = (operation.get("summary", name), operation.get("description", ""))
    return T.OPERATIONS.get(name, own)


def _tool(path: str, method: str, operation: dict, models: dict) -> Tool:
    name = operation["operationId"]
    title, description = words(operation)
    properties: dict[str, Any] = {}
    required: list[str] = []
    places: dict[str, set[str]] = {"path": set(), "query": set()}
    for given in operation.get("parameters", []):
        if given["in"] not in places:
            continue
        places[given["in"]].add(given["name"])
        properties[given["name"]] = _schema(given["schema"], models)
        if given.get("description"):
            properties[given["name"]]["description"] = given["description"]
        if given.get("required"):
            required.append(given["name"])
    body = _body(operation, models)
    if body:
        clash = properties.keys() & body.get("properties", {}).keys()
        if clash:
            raise RuntimeError(f"{name}: {clash} is both a parameter and a body field")
        properties |= body.get("properties", {})
        required += body.get("required", [])
    schema: dict[str, Any] = {
        "type": "object", "properties": properties, "additionalProperties": False,
    }
    if required:
        schema["required"] = required
    effect: Effect = "write"
    if only_reads(method, path):
        effect = "read"
    elif method == "DELETE":
        effect = "delete"
    return Tool(
        name=name, title=title, description=description, input_schema=schema, effect=effect,
        core=name in CORE or path.startswith("/api/me/"), method=method, path=path,
        path_names=frozenset(places["path"]), query_names=frozenset(places["query"]),
    )


def _application():
    from app.api.main import app  # it includes the MCP router, which needs this module

    return app


def document() -> dict:
    """The whole OpenAPI document of the application, before anyone's part is taken from it."""
    return _application().openapi()


def belongs(path: str, side: Side) -> bool:
    return not people_only(path) and (path.startswith(_PREFIX[side]) or path in _SHARED)


@lru_cache
def _all(side: Side) -> dict[str, Tool]:
    spec = document()
    models = spec["components"]["schemas"]
    found = {}
    for path, methods in spec["paths"].items():
        if not belongs(path, side):
            continue
        for method, operation in methods.items():
            if _callable(operation):
                tool = _tool(path, method.upper(), operation, models)
                found[tool.name] = tool
    return found


def catalog(side: Side = "coach") -> list[Tool]:
    return list(_all(side).values())


def get(name: str, side: Side = "coach") -> Tool | None:
    return _all(side).get(name)


def _plain(text: str) -> str:
    return text.lower().replace("ي", "ی").replace("ك", "ک").replace("‌", " ").replace("_", " ")


def search(query: str, side: Side = "coach", limit: int = 15) -> list[Tool]:
    """The tools that speak of these words, in Persian or English, the closest first."""
    asked = _plain(query)
    for said, ours in T.SAME_WORDS.items():
        asked = asked.replace(said, ours)
    words = asked.split()
    if not words:
        return []
    scored = []
    for tool in catalog(side):
        near = _plain(f"{tool.name} {tool.title}")
        far = _plain(tool.description)
        score = sum(3 if word in near else 1 if word in far else 0 for word in words)
        if score:
            scored.append((-score, tool.name, tool))
    return [tool for _, _, tool in sorted(scored, key=lambda row: row[:2])[:limit]]


# --- running one ---


def _errors(detail: Any) -> str:
    """FastAPI's list of validation errors as one line."""
    if not isinstance(detail, list):
        return str(detail)
    lines = []
    for error in detail[:8]:
        place = ".".join(str(p) for p in error.get("loc", []) if p not in ("body", "query", "path"))
        lines.append(f"{place}: {error.get('msg', '')}" if place else str(error.get("msg", "")))
    return T.BAD_ARGUMENTS.format(errors="; ".join(lines))


def _fit(text: str) -> str:
    """An answer a model can hold. A long list keeps its first rows and says so."""
    if len(text) <= MAX_CHARS:
        return text
    rows = json.loads(text)
    if not isinstance(rows, list):
        return f"{T.TOO_LARGE.format(n=len(text))}\n{text[:MAX_CHARS]}"
    kept, size = [], 0
    for row in rows:
        size += len(json.dumps(row, ensure_ascii=False, separators=(",", ":"))) + 1
        if size > MAX_CHARS:
            break
        kept.append(row)
    return json.dumps(
        {"rows": kept, "shown": len(kept), "total": len(rows),
         "note": T.TOO_LARGE.format(n=len(text))},
        ensure_ascii=False, separators=(",", ":"),
    )


async def _send(tool: Tool, arguments: dict[str, Any], actor: Actor) -> httpx.Response:
    application = _application()

    async def as_actor(scope, receive, send) -> None:
        await application({**scope, ACTOR: actor}, receive, send)

    path = tool.path
    for name in tool.path_names:
        path = path.replace("{" + name + "}", quote(str(arguments[name]), safe=""))
    query = {
        name: arguments[name] for name in tool.query_names if arguments.get(name) is not None
    }
    outside = tool.path_names | tool.query_names
    body = {name: value for name, value in arguments.items() if name not in outside}
    transport = httpx.ASGITransport(app=as_actor, raise_app_exceptions=False)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://gymcore", timeout=_TIMEOUT
    ) as client:
        # A body of nothing is still a body where one is asked for: every field may be optional.
        asks = tool.input_schema["properties"].keys() - outside
        return await client.request(tool.method, path, params=query, json=body if asks else None)


def run(name: str, arguments: dict[str, Any] | None, actor: Actor, side: Side = "coach") -> Result:
    """Run one tool as `actor`. Call it from a worker thread (a plain `def` route), never inside
    an event loop, and without an open transaction: the route opens its own session."""
    tool = get(name, side)
    if tool is None:
        return Result(False, T.UNKNOWN_TOOL.format(name=name))
    arguments = arguments or {}
    known, needed = tool.input_schema["properties"], tool.input_schema.get("required", [])
    wrong = [f"{key}: unknown" for key in arguments if key not in known]
    wrong += [f"{key}: required" for key in needed if key not in arguments]
    if wrong:
        return Result(False, T.BAD_ARGUMENTS.format(errors="; ".join(wrong)))
    try:
        answer = asyncio.run(_send(tool, arguments, actor))
    except Exception:
        log.exception("tool %s failed", name)
        return Result(False, T.FAILED)
    if answer.is_success:
        return Result(True, _fit(answer.text) if answer.content else T.DONE)
    try:
        detail = answer.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return Result(False, T.FAILED)
    return Result(False, _errors(detail))
