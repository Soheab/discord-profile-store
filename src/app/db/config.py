from pathlib import Path
from typing import Any

import msgspec
from advanced_alchemy.extensions.litestar import (
    AlembicAsyncConfig,
    AsyncSessionConfig,
    EngineConfig,
    SQLAlchemyAsyncConfig,
)
lazy from litestar.connection import ASGIConnection
lazy from sqlalchemy.ext.asyncio import AsyncSession

lazy from app.config import DatabaseConfig

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def create_db_config(
    database: DatabaseConfig, *, schema: str | None = None, create_all: bool = False
) -> SQLAlchemyAsyncConfig:
    """Build the SQLAlchemy config the plugin and Alembic share.

    Parameters
    ----------
    database : DatabaseConfig
        Connection settings from app.toml.
    schema : str, optional
        Pin the ``search_path`` to this schema. The tests give every test
        its own empty schema on the shared test database this way.
    create_all : bool
        Create missing tables at startup instead of relying on migrations.
        Only the tests do this.
    """
    connect_args: dict[str, Any] = {"ssl": database.sslmode}
    if schema is not None:
        connect_args["server_settings"] = {"search_path": schema}
    return SQLAlchemyAsyncConfig(
        connection_string=database.url,
        engine_config=EngineConfig(
            connect_args=connect_args,
            json_serializer=lambda value: msgspec.json.encode(value).decode(),
            json_deserializer=msgspec.json.decode,
            pool_pre_ping=True,
        ),
        session_config=AsyncSessionConfig(expire_on_commit=False),
        before_send_handler="autocommit_include_redirects",
        create_all=create_all,
        alembic_config=AlembicAsyncConfig(
            script_location=str(MIGRATIONS_DIR),
            script_config=str(MIGRATIONS_DIR / "alembic.ini"),
            version_table_name="alembic_version",
            # Render our column types by bare name; the revision template imports them.
            user_module_prefix="",
        ),
    )


def request_session(connection: ASGIConnection[Any, Any, Any, Any]) -> AsyncSession:
    """Get the request's session for code that runs before handler DI, like guards.

    It's the same session the handler's services get, so a guard's reads
    and the handler's writes share one transaction.
    """
    config: SQLAlchemyAsyncConfig = connection.app.state.db_config
    return config.provide_session(connection.app.state, connection.scope)
