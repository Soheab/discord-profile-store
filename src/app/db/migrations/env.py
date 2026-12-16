import asyncio
from typing import Any, cast

from advanced_alchemy.base import metadata_registry
from alembic import context
from alembic.autogenerate import rewriter
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import AsyncEngine, async_engine_from_config
lazy from advanced_alchemy.alembic.commands import AlembicCommandConfig
lazy from sqlalchemy.engine import Connection

# Importing the models registers their tables on the shared metadata.
import app.db.models  # noqa: F401

config = cast("AlembicCommandConfig", context.config)
writer = rewriter.Rewriter()


def _configure(**options: Any) -> None:
    context.configure(
        target_metadata=metadata_registry.get(config.bind_key),
        compare_type=config.compare_type,
        version_table=config.version_table_name,
        version_table_schema=config.version_table_schema,
        version_table_pk=config.version_table_pk,
        user_module_prefix=config.user_module_prefix,
        render_as_batch=config.render_as_batch,
        process_revision_directives=writer,
        **options,
    )


def run_migrations_offline() -> None:
    """Write the migration SQL out instead of running it against a database."""
    _configure(url=config.db_url, literal_binds=True, dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    """Run the pending migrations on an open connection.

    Parameters
    ----------
    connection : Connection
        A synchronous connection, as handed over by ``run_sync``.
    """
    _configure(connection=connection)
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    """Connect to the database and run the pending migrations.

    The app's own engine is reused when Advanced Alchemy passes one in, so
    migrations connect exactly like the app does.
    """
    engine = config.engine
    if engine is None:
        settings = config.get_section(config.config_ini_section) or {}
        settings["sqlalchemy.url"] = config.db_url
        engine = async_engine_from_config(settings, prefix="sqlalchemy.", poolclass=pool.NullPool)
    connectable = cast("AsyncEngine", engine)
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(run_migrations_online())
