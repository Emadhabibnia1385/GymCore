"""The API explained to whoever builds on it: an OpenAPI document and a guide in Markdown.

Both are drawn from the routes when asked for, so they never fall behind the code. Nothing here
is public: the routes that hand them out ask for a sign-in or a key.
"""

from __future__ import annotations

import json
from copy import deepcopy
from functools import lru_cache

from app.api import tools
from app.api.tools import Side
from app.copy import api_texts as T
from app.core.config import get_settings


def base_url() -> str:
    return get_settings().app_base_url.rstrip("/")


def _names_in(node: object) -> set[str]:
    """The models a piece of the document points at."""
    if isinstance(node, dict):
        found = {node["$ref"].rsplit("/", 1)[-1]} if isinstance(node.get("$ref"), str) else set()
        return found.union(*(_names_in(value) for value in node.values()))
    if isinstance(node, list):
        return set().union(*(_names_in(value) for value in node))
    return set()


def openapi(side: Side) -> dict:
    """What this side may call, uploads and files included, with a name for every operation."""
    whole = tools.document()
    paths = {
        path: deepcopy(methods) for path, methods in whole["paths"].items()
        if tools.belongs(path, side)
    }
    for methods in paths.values():
        for operation in methods.values():
            title, description = tools.words(operation)
            operation |= {"summary": title, "description": description}
    models, needed, seen = whole["components"]["schemas"], _names_in(paths), set()
    while needed:
        seen |= needed
        needed = set().union(*(_names_in(models[name]) for name in needed)) - seen
    return {
        "openapi": whole["openapi"],
        "info": {**whole["info"], "title": T.DOCS_TITLE, "description": T.DOCS_DESCRIPTION},
        "servers": [{"url": base_url() or "/"}],
        "security": [{"key": []}],
        "paths": paths,
        "components": {
            "schemas": {name: models[name] for name in sorted(seen)},
            "securitySchemes": {
                "key": {"type": "http", "scheme": "bearer", "description": T.DOCS_KEY}
            },
        },
    }


@lru_cache
def _operations(side: Side) -> str:
    lines = []
    for tool in tools.catalog(side):
        fields = json.dumps(tool.input_schema["properties"], ensure_ascii=False)
        needed = ", ".join(tool.input_schema.get("required", [])) or "nothing"
        lines += [
            f"### `{tool.name}`: {tool.title}", "",
            f"`{tool.method} {tool.path}` ({tool.effect}). {tool.description}", "",
            f"Required: {needed}. Fields: `{fields}`", "",
        ]
    return "\n".join(lines)


def guide(side: Side) -> str:
    return T.GUIDE.format(url=base_url() or "https://YOUR-PANEL", operations=_operations(side))
