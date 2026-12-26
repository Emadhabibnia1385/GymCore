"""The platform's own database: the schema `platform` on PostgreSQL, a file on SQLite."""

from __future__ import annotations

from collections.abc import Generator
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import Engine, event
from sqlalchemy.orm import Session

from app.core.config import base_settings
from app.db.session import build_engine, engine, sqlite_beside
from app.platform.models import SCHEMA


@lru_cache
def platform_engine() -> Engine:
    if not base_settings().is_sqlite:
        return engine  # every table is written with its schema
    own = build_engine(f"sqlite:///{sqlite_beside('platform')}")

    @event.listens_for(own, "connect")
    def _keep_references(connection, _record) -> None:
        connection.execute("PRAGMA foreign_keys=ON")

    return own.execution_options(schema_translate_map={SCHEMA: None})


@contextmanager
def platform_scope() -> Generator[Session, None, None]:
    """Commits at the end, or keeps nothing."""
    with Session(platform_engine(), autoflush=False, expire_on_commit=False) as db, db.begin():
        yield db
