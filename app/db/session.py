"""Engine and session factory.

`get_db` is the FastAPI dependency; bots and workers use `SessionLocal`
directly via `session_scope()`.
"""

from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings


def _create_engine():
    settings = get_settings()
    kwargs: dict = {"pool_pre_ping": True}
    if settings.database_url.startswith("sqlite"):
        kwargs["connect_args"] = {"check_same_thread": False}
        # Opening the file costs next to nothing, waiting for a pooled connection can stop
        # the panel: a page of exercise pictures took all 15, and the requests that waited
        # held every worker thread the others needed to give theirs back.
        kwargs["poolclass"] = NullPool
    else:
        # More than the 40 worker threads can ask for at once, for the same reason.
        kwargs.update(pool_size=20, max_overflow=40)
    return create_engine(settings.database_url, **kwargs)


engine = _create_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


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
