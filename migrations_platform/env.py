"""Alembic for the platform's own tables (app/platform/models.py), apart from the coaches'.

    `python -m app.platform.provision` upgrades it.
"""

from alembic import context

from app.core.config import base_settings
from app.platform.db import platform_engine
from app.platform.models import SCHEMA, PlatformBase

ours = None if base_settings().is_sqlite else SCHEMA


def _name(name, type_, _parents) -> bool:
    return type_ != "schema" or name == ours


def _run(connection) -> None:
    context.configure(
        connection=connection, target_metadata=PlatformBase.metadata, compare_type=True,
        version_table="platform_version", version_table_schema=ours,
        include_schemas=ours is not None, include_name=_name, render_as_batch=ours is None,
    )
    with context.begin_transaction():
        context.run_migrations()


given = context.config.attributes.get("connection")
if given is not None:
    _run(given)
else:
    with platform_engine().connect() as own:
        _run(own)
