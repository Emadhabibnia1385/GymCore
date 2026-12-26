"""The panel's operations for the coach's assistant: the same list the MCP server gives, run as
the signed-in coach through the real routes, so access and every rule are checked there."""

from __future__ import annotations

from app.models import WebSession
from app.services.assistant.coach_tools import Operation

# A list of names: it is read to find anyone at all, and must not make every change wait.
_NAMES = {"admin_students"}
# It answers with a password, which has no place in a conversation with a model.
_NEVER = {"admin_web_access"}


class ApiPanel:
    def __init__(self, session: WebSession):
        # Here, not above: the list is made from the app's routes, and ours are among them.
        from app.api import tools

        self._tools = tools
        self._actor = tools.Actor(
            person_id=session.person_id, telegram_user_id=session.telegram_user_id
        )
        self._all: dict[str, Operation] = {
            tool.name: tool for tool in tools.catalog("coach") if tool.name not in _NEVER
        }

    def core(self) -> list[Operation]:
        return [tool for tool in self._all.values() if tool.core]

    def find(self, words: str) -> list[Operation]:
        words = words.replace("شاگرد", "ورزشکار")  # a coach says both, the panel only one
        return [tool for tool in self._tools.search(words, "coach") if tool.name in self._all]

    def get(self, name: str) -> Operation | None:
        return self._all.get(name)

    def outside(self, name: str) -> bool:
        return name in self._tools.OUTSIDE_WORDS and name not in _NAMES

    def call(self, name: str, arguments: dict) -> tuple[bool, str]:
        result = self._tools.run(name, arguments, self._actor, "coach")
        return result.ok, result.text
