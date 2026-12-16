import asyncio
import contextlib
import importlib
import importlib.util
import pkgutil
from pathlib import Path
lazy from collections.abc import AsyncGenerator
lazy from types import ModuleType

from advanced_alchemy.extensions.litestar import SQLAlchemyAsyncConfig, SQLAlchemyPlugin
from litestar import Controller, Litestar
from litestar.config.cors import CORSConfig
from litestar.datastructures import State
from litestar.static_files import create_static_files_router
from oauthcord import Client as OAuthClient

import app.domain
from app.config import AppConfig, load_config
from app.db import create_db_config
from app.domain.accounts.crypto import CredentialCrypto
from app.domain.accounts.services import DiscordAccounts
from app.domain.accounts.tasks import sweep_idle_accounts
from app.domain.analytics.services import AnalyticsService
from app.domain.analytics.visits import VisitLogger
from app.domain.auth.services import OAuthStateStore, SessionService
from app.lib.csrf import csrf_before_request
from app.lib.dependencies import DEPENDENCIES
from app.lib.discord import DiscordHTTP
from app.lib.errors import EXCEPTION_HANDLERS
from app.lib.rate_limit import RateLimiter

PACKAGE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = PACKAGE_DIR / "static"


def discover_controllers(package: ModuleType = app.domain) -> list[type[Controller]]:
    """Find the controllers of every feature package.

    Each ``<package>.<feature>.controllers`` module is imported and the
    :class:`~litestar.Controller` subclasses it defines are collected, so a
    new feature only needs a ``controllers.py``. Feature packages are listed
    with :func:`pkgutil.iter_modules`, a single directory scan; nothing else
    under the package is imported.

    Parameters
    ----------
    package : ModuleType
        The package holding one subpackage per feature.

    Returns
    -------
    list of type[Controller]
        In feature order, then definition order, so routing is stable.
    """
    controllers: list[type[Controller]] = []
    for feature in sorted(pkgutil.iter_modules(package.__path__), key=lambda info: info.name):
        name = f"{package.__name__}.{feature.name}.controllers"
        if not feature.ispkg or importlib.util.find_spec(name) is None:
            continue
        module = importlib.import_module(name)
        controllers.extend(
            value
            for value in vars(module).values()
            if isinstance(value, type) and issubclass(value, Controller) and value.__module__ == module.__name__
        )
    return controllers


async def _clean_up(db_config: SQLAlchemyAsyncConfig, config: AppConfig) -> None:
    async with db_config.get_session() as session:
        await SessionService(session=session).delete_expired()
        await AnalyticsService(session=session).delete_expired(config.analytics)
        await session.commit()


def create_app(config: AppConfig | None = None, *, db_config: SQLAlchemyAsyncConfig | None = None) -> Litestar:
    """Build the app.

    Parameters
    ----------
    config : AppConfig, optional
        Settings; loaded from app.toml when omitted.
    db_config : SQLAlchemyAsyncConfig, optional
        Database setup; built from ``config.database`` when omitted. The
        tests pass one pinned to a throwaway schema.
    """
    config = config or load_config()
    db_config = db_config or create_db_config(config.database)

    @contextlib.asynccontextmanager
    async def lifespan(app: Litestar) -> AsyncGenerator[None]:
        http = await DiscordHTTP.create(config.discord)
        accounts = DiscordAccounts(http, config.discord)
        oauth_client = OAuthClient(
            client_id=config.oauth.client_id,
            client_secret=config.oauth.client_secret,
            redirect_uri=config.oauth.redirect_uri,
            scopes=list(config.oauth.scopes),
        )
        app.state.update(discord_accounts=accounts, oauth_client=oauth_client)
        sweeper = asyncio.create_task(sweep_idle_accounts(accounts))
        visit_task = asyncio.create_task(app.state.visit_logger.run())
        try:
            yield
        finally:
            visit_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await visit_task
            sweeper.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await sweeper
            await accounts.close()
            await http.close()
            await oauth_client.close()

    async def clean_up_on_startup() -> None:
        await _clean_up(db_config, config)

    return Litestar(
        route_handlers=[
            *discover_controllers(),
            create_static_files_router(path="/static", directories=[STATIC_DIR]),
        ],
        dependencies=DEPENDENCIES,
        plugins=[SQLAlchemyPlugin(config=db_config)],
        state=State(
            {
                "config": config,
                "visit_logger": VisitLogger(
                    config.analytics.visit_webhook_url,
                    config.analytics.visit_webhook_interval_seconds,
                    config.analytics.visit_webhook_timeout_seconds,
                ),
                "db_config": db_config,
                "crypto": CredentialCrypto(
                    config.security.user_token_encryption_key,
                    config.security.user_token_encryption_key_version,
                ),
                "oauth_states": OAuthStateStore(config.session.oauth_state_ttl_seconds),
                "rate_limiter": RateLimiter(),
            }
        ),
        lifespan=[lifespan],
        on_startup=[clean_up_on_startup],
        before_request=csrf_before_request,
        cors_config=CORSConfig(
            allow_origins=list(config.security.allowed_origins),
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        ),
        exception_handlers=EXCEPTION_HANDLERS,
        request_max_body_size=config.security.max_request_body_bytes,
        debug=False,
    )
