"""The panel's operations for the coach's assistant: the same list the MCP server gives, run as
the signed-in coach through the real routes, so access and every rule are checked there."""

from __future__ import annotations

from app.api import tools
from app.models import WebSession


class ApiPanel:
    def __init__(self, session: WebSession):
        self._actor = tools.Actor(
            person_id=session.person_id, telegram_user_id=session.telegram_user_id
        )
        self._all = {tool.name: tool for tool in tools.catalog("coach")}

    def core(self) -> list[tools.Tool]:
        return [tool for tool in self._all.values() if tool.core]

    def find(self, words: str) -> list[tools.Tool]:
        return tools.search(words, "coach")

    def get(self, name: str) -> tools.Tool | None:
        return self._all.get(name)

    def call(self, name: str, arguments: dict) -> tuple[bool, str]:
        result = tools.run(name, arguments, self._actor, "coach")
        return result.ok, result.text
