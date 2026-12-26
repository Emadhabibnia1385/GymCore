"""Alembic migration environment.

The database URL and target metadata both come from the application itself, so
migrations always target the same schema the models define and the same
database `.env` configures.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

import app.models  # noqa: F401 — register every table on Base.metadata
from app.core.config import base_settings
from app.db.base import Base

config = context.config
# Handed over by app/platform/provision.py: another coach's database, inside a running service
# whose logging must stay as it is.
given = config.attributes.get("connection")
if config.config_file_name is not None and given is None:
    fileConfig(config.config_file_name)

# Single source of truth for the connection string.
config.set_main_option("sqlalchemy.url", base_settings().database_url)

target_metadata = Base.metadata

# Retired v1 tables that still hold history. They have no model any more, so
# autogenerate would otherwise propose dropping them and quietly destroy the
# audit trail. Keep the rows; keep the tables out of autogenerate.
RETIRED_TABLES = {"reminder_logs"}


def include_object(obj, name, type_, reflected, compare_to) -> bool:
    """Skip retired tables so autogenerate never emits a DROP for them."""
    if type_ == "table" and name in RETIRED_TABLES:
        return False
    return True


def run_migrations_offline() -> None:
    """Emit SQL to stdout without a live DB connection (`alembic upgrade --sql`)."""
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        include_object=include_object,
        render_as_batch=True,  # required for SQLite ALTER support
    )
    with context.begin_transaction():
        context.run_migrations()


def _run(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        include_object=include_object,
        render_as_batch=True,  # required for SQLite ALTER support
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    if given is not None:
        _run(given)
        return
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        _run(connection)


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
