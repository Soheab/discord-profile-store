import os
import secrets
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import parse_qs, urlparse
lazy from collections.abc import AsyncGenerator

import asyncpg
import pytest
from discord.tracking import HeadersContext
from litestar.testing import AsyncTestClient
from sqlalchemy import text
lazy from advanced_alchemy.extensions.litestar import SQLAlchemyAsyncConfig
lazy from litestar import Litestar

from app.config import (
    AppConfig,
    DatabaseConfig,
    DiscordConfig,
    GeneralConfig,
    OAuthConfig,
    SecurityConfig,
    SessionConfig,
)
from app.db import create_db_config
from app.lib.discord import DiscordHTTP
from app.lib.discord.errors import DiscordUnavailableError
from app.server.core import create_app

TEST_KEY = bytes(range(32))
ALLOWED_ORIGIN = "http://testserver.local"

# The suite runs against a real PostgreSQL database (see scripts/pg_setup.sql),
# one fresh schema per test. Point it elsewhere with the TEST_DB_* variables.
TEST_DB = DatabaseConfig(
    host=os.environ.get("TEST_DB_HOST", "127.0.0.1"),
    port=int(os.environ.get("TEST_DB_PORT", "5432")),
    name=os.environ.get("TEST_DB_NAME", "profile_store_test"),
    user=os.environ.get("TEST_DB_USER", "profile_store_test"),
    password=os.environ.get("TEST_DB_PASSWORD", ""),
    sslmode="prefer",
)


def make_config(*, enable_user_token_operations: bool = True, enable_api_console: bool = True) -> AppConfig:
    return AppConfig(
        app=GeneralConfig(dev_mode=True),
        database=TEST_DB,
        oauth=OAuthConfig(
            client_id="1234",
            client_secret="test-secret",
            redirect_uri=f"{ALLOWED_ORIGIN}/auth/callback",
            scopes=("identify",),
        ),
        session=SessionConfig(cookie_name="session-dev", max_age_seconds=3600, secure=False),
        security=SecurityConfig(
            user_token_encryption_key=TEST_KEY,
            user_token_encryption_key_version=1,
            allowed_origins=(ALLOWED_ORIGIN,),
            enable_user_token_operations=enable_user_token_operations,
            enable_api_console=enable_api_console,
        ),
    )


def fake_discord_user(user_id: int = 111, username: str = "tester") -> dict[str, Any]:
    return {"id": str(user_id), "username": username, "global_name": "Tester", "avatar": "avatarhash"}


class FakeGuild:
    def __init__(self, guild_id: int, name: str) -> None:
        self.id = guild_id
        self.name = name
        self.icon = None


class FakeOAuthSession:
    def __init__(self, user: dict[str, Any]) -> None:
        self.user = user
        self.http = self
        self.token = object()
        self.closed = False
        self.guilds = [FakeGuild(9001, "Test Guild")]

    async def get_current_user(self, token: object) -> dict[str, Any]:
        assert token is self.token
        return self.user

    async def get_current_user_guilds(self) -> list[FakeGuild]:
        return self.guilds

    async def close(self) -> None:
        self.closed = True


class FakeOAuthClient:
    """Stands in for ``oauthcord.Client``, without network access."""

    def __init__(self) -> None:
        self.user = fake_discord_user()
        self.exchanged: list[str] = []
        self.last_session: FakeOAuthSession | None = None
        self.fail_exchange = False

    def get_authorization_url(self, *, state: str | None = None) -> str:
        return f"https://discord.com/oauth2/authorize?client_id=1234&state={state}"

    async def exchange_token(self, code: str) -> FakeOAuthSession:
        if self.fail_exchange:
            raise RuntimeError("exchange failed")
        self.exchanged.append(code)
        self.last_session = FakeOAuthSession(self.user)
        return self.last_session

    async def close(self) -> None:
        pass


@pytest.fixture(autouse=True)
def offline_discord(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never touch the network: a fixed browser identity, and every request fails fast."""
    context = HeadersContext(
        super_properties={"browser_user_agent": "Mozilla/5.0 (tests)", "client_build_number": 1},
        browser_major_version=136,
    )

    async def create(cls: type[DiscordHTTP], config: DiscordConfig) -> DiscordHTTP:
        return cls(context, config)

    async def send(self: DiscordHTTP, *args: Any, **kwargs: Any) -> Any:
        raise DiscordUnavailableError

    async def read_cdn(self: DiscordHTTP, url: str) -> bytes | None:
        return None

    monkeypatch.setattr(DiscordHTTP, "create", classmethod(create))
    monkeypatch.setattr(DiscordHTTP, "_send", send)
    monkeypatch.setattr(DiscordHTTP, "read_cdn", read_cdn)


@asynccontextmanager
async def test_schema() -> AsyncGenerator[str]:
    """A fresh, empty schema on the test database, dropped afterwards."""
    schema = f"test_{secrets.token_hex(8)}"
    conn = await asyncpg.connect(TEST_DB.dsn)
    try:
        await conn.execute(f'CREATE SCHEMA "{schema}"')
        yield schema
    finally:
        await conn.execute(f'DROP SCHEMA "{schema}" CASCADE')
        await conn.close()


def schema_db_config(schema: str) -> SQLAlchemyAsyncConfig:
    return create_db_config(TEST_DB, schema=schema, create_all=True)


@asynccontextmanager
async def running_app(config: AppConfig) -> AsyncGenerator[AsyncTestClient[Litestar]]:
    async with test_schema() as schema:
        app = create_app(config, db_config=schema_db_config(schema))
        async with AsyncTestClient(app=app) as test_client:
            test_client.app.state.oauth_client = FakeOAuthClient()
            yield test_client


@pytest.fixture
async def client() -> AsyncGenerator[AsyncTestClient[Litestar]]:
    async with running_app(make_config()) as test_client:
        yield test_client


@pytest.fixture
async def disabled_tokens_client() -> AsyncGenerator[AsyncTestClient[Litestar]]:
    async with running_app(make_config(enable_user_token_operations=False)) as test_client:
        yield test_client


def _run_on_app_loop(client: AsyncTestClient[Litestar], query: str, fetch: bool) -> Any:
    # The app runs on its own event loop inside the test client's portal,
    # so its engine has to be used from there.
    db_config: SQLAlchemyAsyncConfig = client.app.state.db_config

    async def run() -> Any:
        async with db_config.get_engine().begin() as conn:
            result = await conn.execute(text(query))
            return [dict(row) for row in result.mappings()] if fetch else None

    with client.portal() as portal:
        return portal.call(run)


def db_rows(client: AsyncTestClient[Litestar], query: str) -> list[dict[str, Any]]:
    """Run a query against the app's schema and return the rows."""
    return _run_on_app_loop(client, query, fetch=True)


def db_exec(client: AsyncTestClient[Litestar], query: str) -> None:
    """Run a statement against the app's schema."""
    _run_on_app_loop(client, query, fetch=False)


def csrf_headers() -> dict[str, str]:
    return {"origin": ALLOWED_ORIGIN}


async def do_login(client: AsyncTestClient[Litestar], *, discord_user_id: int = 111, username: str = "tester") -> None:
    """Run the mocked OAuth2 login, leaving the session cookie set."""
    fake: FakeOAuthClient = client.app.state.oauth_client
    fake.user = fake_discord_user(discord_user_id, username)
    login = await client.get("/auth/login", follow_redirects=False)
    assert login.status_code < 400
    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    callback = await client.get("/auth/callback", params={"code": "good-code", "state": state}, follow_redirects=False)
    assert callback.status_code < 400, callback.text
