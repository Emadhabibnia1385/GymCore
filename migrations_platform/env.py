"""Alembic for the platform's own tables (app/platform/models.py), apart from the coaches'.

    `python -m app.platform.provision` upgrades it.
"""

from alembic import context
from sqlalchemy import BLANK_SCHEMA, MetaData

from app.core.config import base_settings
from app.platform.db import platform_engine
from app.platform.models import SCHEMA, PlatformBase

ours = None if base_settings().is_sqlite else SCHEMA


def _name(name, type_, _parents) -> bool:
    return type_ != "schema" or name == ours


def _tables() -> MetaData:
    """The models as this database has them: SQLite knows no schema, and a revision written by
    comparing would otherwise make every table again and drop the real ones."""
    if ours is not None:
        return PlatformBase.metadata
    flat = MetaData(naming_convention=PlatformBase.metadata.naming_convention)
    for table in PlatformBase.metadata.sorted_tables:
        table.to_metadata(flat, schema=None, referred_schema_fn=lambda *_: BLANK_SCHEMA)
    return flat


def _run(connection) -> None:
    context.configure(
        connection=connection, target_metadata=_tables(), compare_type=True,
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
