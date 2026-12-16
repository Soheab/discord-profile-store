from typing import Any

from advanced_alchemy.extensions.litestar.providers import create_service_provider
from litestar.di import Provide
lazy from litestar import Request
lazy from litestar.datastructures import State

from app.domain.accounts.services import CredentialService, DiscordAccounts, UserTokenService
from app.domain.analytics.services import AnalyticsService
from app.domain.auth.guards import resolve_session
from app.domain.auth.services import SessionService, UserService
from app.domain.legal.services import LegalService
from app.domain.profiles.services import GuildProfileService, ProfileService
from app.domain.servers.services import UserGuildService
from app.lib.errors import TokenRequiredError
lazy from app.config import AppConfig
lazy from app.db.models import User, UserSession
lazy from app.domain.accounts.crypto import CredentialCrypto
lazy from app.lib.discord import DiscordAccount


def provide_config(state: State) -> AppConfig:
    """Provide the loaded app.toml."""
    return state.config


async def provide_auth_session(request: Request[Any, Any, Any]) -> UserSession | None:
    """Provide the session making this request, as the guard resolved it."""
    return await resolve_session(request)


def provide_auth_user(auth_session: UserSession | None) -> User | None:
    """Return the signed-in user."""
    return auth_session.user if auth_session is not None else None


def provide_tokens(state: State, credentials: CredentialService) -> UserTokenService:
    """Token storage and Discord logins for this request."""
    accounts: DiscordAccounts = state.discord_accounts
    crypto: CredentialCrypto = state.crypto
    return UserTokenService(credentials, accounts, crypto, state.config)


async def provide_account(auth_user: User | None, tokens: UserTokenService) -> DiscordAccount | None:
    """Provide the signed-in user's Discord account, logged in from their stored token."""
    return await tokens.account_for(auth_user) if auth_user is not None else None


def provide_discord(account: DiscordAccount | None) -> DiscordAccount:
    """Provide the Discord account, or answer 409 when there's no working token.

    Handlers that only make sense with a token ask for ``discord``; ones
    that work either way ask for ``account``.
    """
    if account is None:
        raise TokenRequiredError
    return account


DEPENDENCIES: dict[str, Provide] = {
    "config": Provide(provide_config, sync_to_thread=False),
    "auth_session": Provide(provide_auth_session),
    "auth_user": Provide(provide_auth_user, sync_to_thread=False),
    "tokens": Provide(provide_tokens, sync_to_thread=False),
    "account": Provide(provide_account),
    "discord": Provide(provide_discord, sync_to_thread=False),
    "users": Provide(create_service_provider(UserService)),
    "sessions": Provide(create_service_provider(SessionService)),
    "credentials": Provide(create_service_provider(CredentialService)),
    "profiles": Provide(create_service_provider(ProfileService)),
    "guild_profiles": Provide(create_service_provider(GuildProfileService)),
    "user_guilds": Provide(create_service_provider(UserGuildService)),
    "legal": Provide(create_service_provider(LegalService)),
    "analytics": Provide(create_service_provider(AnalyticsService)),
}
"""Every app-wide dependency, by the parameter name handlers ask for."""
