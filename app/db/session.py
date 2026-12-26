"""Engines and sessions.

`get_db` is the FastAPI dependency; bots and workers use `session_scope()`. Both open the
database of the coach the code runs for (core/tenancy.py), and a session stays with that coach
for its whole life.

On PostgreSQL every coach has a schema in one database and all share one pool: each transaction
begins by choosing the schema with SET LOCAL, which PostgreSQL forgets when the transaction
ends, so a connection goes back to the pool belonging to nobody. On SQLite every coach has a file.
"""

import re
from collections.abc import Generator
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core import tenancy
from app.core.config import base_settings

_SCHEMA = re.compile(r"^ws_[1-9][0-9]*$")


def build_engine(url: str) -> Engine:
    kwargs: dict = {"pool_pre_ping": True}
    if url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        # Opening the file costs next to nothing, waiting for a pooled connection can stop
        # the panel: a page of exercise pictures took all 15, and the requests that waited
        # held every worker thread the others needed to give theirs back.
        kwargs["poolclass"] = NullPool
    else:
        # More than the 40 worker threads can ask for at once, for the same reason.
        kwargs.update(pool_size=20, max_overflow=40)
    return create_engine(url, **kwargs)


# The installation's own database: the first coach's, and the only one without a platform.
engine = build_engine(base_settings().database_url)


def checked_schema(schema: str) -> str:
    """Our own names only: this one is written into SQL, where a parameter is not possible."""
    if not _SCHEMA.match(schema):
        raise ValueError(f"not a workspace schema: {schema!r}")
    return schema


def sqlite_beside(name: str) -> Path:
    """`gymcore.db` → `gymcore-<name>.db` beside it. The installer never touches *.db files."""
    path = Path(make_url(base_settings().database_url).database or "gymcore.db")
    return path.with_name(f"{path.stem}-{name}{path.suffix or '.db'}")


@lru_cache(maxsize=None)
def _sqlite_engine(schema: str) -> Engine:
    path = sqlite_beside(checked_schema(schema))
    if not path.is_file():  # SQLite would make an empty one, and a lost file would look new
        raise tenancy.NoWorkspaceError(f"the database file of {schema} is missing")
    return build_engine(f"sqlite:///{path}")


def _engine_of(workspace: tenancy.Workspace) -> Engine:
    if workspace.schema is None or not base_settings().is_sqlite:
        return engine
    return _sqlite_engine(workspace.schema)


_factory = sessionmaker(autoflush=False, expire_on_commit=False)


def SessionLocal() -> Session:  # noqa: N802 - the name every caller knows
    """A session on the current coach's database."""
    workspace = tenancy.current()
    session = _factory(bind=_engine_of(workspace))
    if tenancy.is_multi() and not base_settings().is_sqlite:
        session.info["search_path"] = (
            "public" if workspace.schema is None else checked_schema(workspace.schema)
        )
    return session


@event.listens_for(Session, "after_begin")
def _choose_schema(session: Session, _transaction, connection) -> None:
    path = session.info.get("search_path")
    if path is not None:
        connection.exec_driver_sql(f"SET LOCAL search_path TO {path}")


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    """Transactional scope for bots and background jobs."""
    db = SessionLocal()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
