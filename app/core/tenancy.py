"""Whose panel this is: the coach («workspace») the running code works for.

GymCore can serve many coaches from one installation. Each has a database of their own (a
schema on PostgreSQL, a file on SQLite), their own files, bots, secrets and address. Nothing in
the services knows about it: `get_db`, `session_scope` and `get_settings` answer for the
workspace that is current here, and a query cannot reach another coach's rows because they are
not in the database it is asking.

The API sets it from the address of the request (api/workspaces.py), a bot from the token it
listens with, the worker one coach after another. With many coaches on (PLATFORM_DOMAIN), code
that runs for nobody gets an error, never the first coach's data.
"""

from __future__ import annotations

import threading
from collections.abc import Callable, Hashable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar, copy_context
from dataclasses import dataclass, field
from datetime import date

from app.core.config import Settings, base_settings

MAIN_ID = 0

# What the coach's subscription allows. A closed or suspended panel keeps all its data.
OPEN, READ_ONLY, CLOSED, SUSPENDED = "open", "read_only", "closed", "suspended"


class NoWorkspaceError(RuntimeError):
    """Code that needs a coach's data ran without saying which coach."""


@dataclass(frozen=True)
class Workspace:
    id: int
    slug: str
    settings: Settings = field(repr=False)  # holds the bots' tokens
    schema: str | None = None  # None: the installation's own database, the first coach's
    access: str = OPEN
    ends_on: date | None = None  # the last paid (or trial) day
    athletes: int | None = None  # how many may have a running course; None is no limit

    @property
    def is_main(self) -> bool:
        return self.id == MAIN_ID


_current: ContextVar[Workspace | None] = ContextVar("gymcore_workspace", default=None)


def is_multi() -> bool:
    return bool(base_settings().platform_domain)


def main() -> Workspace:
    """The installation's first coach, who also runs the platform."""
    return Workspace(MAIN_ID, "main", base_settings())


def peek() -> Workspace | None:
    return _current.get()


def current() -> Workspace:
    found = _current.get()
    if found is not None:
        return found
    if is_multi():
        raise NoWorkspaceError("no workspace is current; wrap the call in tenancy.use(...)")
    return main()


@contextmanager
def use(workspace: Workspace) -> Iterator[Workspace]:
    token = _current.set(workspace)
    try:
        yield workspace
    finally:
        _current.reset(token)


def key(*parts: Hashable) -> tuple[Hashable, ...]:
    """A key for anything kept in memory, so one coach's never answers for another."""
    return (current().id, *parts)


def start_thread(work: Callable[[], None], name: str | None = None) -> threading.Thread:
    """A daemon thread that works for the same coach as the code that starts it."""
    thread = threading.Thread(target=copy_context().run, args=(work,), name=name, daemon=True)
    thread.start()
    return thread
