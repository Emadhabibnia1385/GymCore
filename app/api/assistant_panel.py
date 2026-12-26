"""The panel's operations for the coach's assistant: the same list the MCP server gives, run as
the signed-in coach through the real routes, so access and every rule are checked there."""

from __future__ import annotations

from app.models import WebSession
from app.services.assistant.coach_tools import Operation


class ApiPanel:
    def __init__(self, session: WebSession):
        # Here, not above: the list is made from the app's routes, and ours are among them.
        from app.api import tools

        self._tools = tools
        self._actor = tools.Actor(
            person_id=session.person_id, telegram_user_id=session.telegram_user_id
        )
        self._all: dict[str, Operation] = {tool.name: tool for tool in tools.catalog("coach")}

    def core(self) -> list[Operation]:
        return [tool for tool in self._all.values() if tool.core]

    def find(self, words: str) -> list[Operation]:
        return self._tools.search(words, "coach")

    def get(self, name: str) -> Operation | None:
        return self._all.get(name)

    def call(self, name: str, arguments: dict) -> tuple[bool, str]:
        result = self._tools.run(name, arguments, self._actor, "coach")
        return result.ok, result.text
