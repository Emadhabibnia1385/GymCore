"""Making a coach's database, and keeping all of them at the same version as the code.

`python -m app.platform.provision` brings the platform's tables and every coach's to the newest
migration; install.sh runs it right after the first coach's own `alembic upgrade head`.
With `--main` it brings the first panel's database there too, from any working directory: that is
how an installation without a checkout of its own starts (deploy/platform.sh).
"""

from __future__ import annotations

import logging
import sys
import threading
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.pool import NullPool

from app.core import tenancy
from app.core.config import base_settings
from app.db.session import checked_schema, engine, session_scope, sqlite_beside
from app.models.setting import KEY_COACH_NAME
from app.platform import registry
from app.platform.db import platform_engine, platform_scope
from app.platform.models import SCHEMA, WorkspaceRow, WorkspaceState
from app.services import bootstrap
from app.services import settings as settings_service

logger = logging.getLogger(__name__)

_ROOT = Path(__file__).resolve().parents[2]
_one_at_a_time = threading.Lock()  # Alembic keeps its context in the module


def _config(folder: str) -> Config:
    config = Config(str(_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(_ROOT / folder))
    return config


def _upgrade(folder: str, connection) -> None:
    config = _config(folder)
    config.attributes["connection"] = connection
    with _one_at_a_time:
        command.upgrade(config, "head")


def migrate_main() -> None:
    with engine.connect() as connection:
        _upgrade("migrations", connection)


def migrate_platform() -> None:
    if not base_settings().is_sqlite:
        with engine.begin() as connection:
            connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
    with platform_engine().connect() as connection:
        _upgrade("migrations_platform", connection)


def migrate_schema(schema: str) -> None:
    """Make the coach's database if it is not there, and bring it to the newest version."""
    schema = checked_schema(schema)
    if base_settings().is_sqlite:
        path = sqlite_beside(schema)
        path.touch(mode=0o600, exist_ok=True)
        own = create_engine(f"sqlite:///{path}", poolclass=NullPool)
    else:
        with engine.begin() as connection:
            connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {schema}"))
        # The schema is the connection's only one, so no migration can touch another's tables.
        own = create_engine(
            base_settings().database_url, poolclass=NullPool,
            connect_args={"options": f"-csearch_path={schema}"},
        )
    with own.connect() as connection:
        _upgrade("migrations", connection)


def build(workspace_id: int) -> None:
    """Everything a new panel needs. Safe to run again after a failure."""
    with platform_scope() as db:
        row = db.get(WorkspaceRow, workspace_id)
        schema, name, ready = row.schema_name, row.account.name, row.state != "BUILDING"
    if ready:
        return
    try:
        migrate_schema(schema)
        blank = tenancy.Workspace(workspace_id, "new", base_settings().model_copy(update={
            "signup_url": "", "telegram_bot_token": "", "bale_bot_token": "",
            "telegram_owner_ids": "", "bale_owner_ids": "",
        }), schema)
        with tenancy.use(blank), session_scope() as db:
            bootstrap.seed_all(db)
            settings_service.set_value(db, KEY_COACH_NAME, name)
        (base_settings().upload_dir / "workspaces" / str(workspace_id)).mkdir(
            parents=True, exist_ok=True
        )
    except Exception as exc:
        logger.exception("building workspace %s failed", workspace_id)
        with platform_scope() as db:
            db.get(WorkspaceRow, workspace_id).problem = type(exc).__name__
        raise
    with platform_scope() as db:
        row = db.get(WorkspaceRow, workspace_id)
        row.state, row.problem = WorkspaceState.READY, None
    registry.forget()


def migrate_all() -> int:
    """How many failed. One broken database is reported and does not hold the others back."""
    migrate_platform()
    with platform_scope() as db:
        schemas = [
            row.schema_name for row in db.scalars(select(WorkspaceRow).order_by(WorkspaceRow.id))
            if row.state != WorkspaceState.BUILDING
        ]
    failed = 0
    for schema in schemas:
        try:
            migrate_schema(schema)
        except Exception:
            logger.exception("migrating %s failed", schema)
            failed += 1
    logger.info("%s coach database(s) checked, %s failed", len(schemas), failed)
    return failed


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    if "--main" in sys.argv[1:]:
        migrate_main()
    if tenancy.is_multi():
        sys.exit(1 if migrate_all() else 0)
    print("PLATFORM_DOMAIN is empty: one coach, nothing more to migrate")
