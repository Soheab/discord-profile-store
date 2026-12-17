import time
from datetime import UTC, datetime

import msgspec
from advanced_alchemy.repository import SQLAlchemyAsyncRepository
from advanced_alchemy.service import SQLAlchemyAsyncRepositoryService

from app.db.models import DiscordCredential, TokenStatus, User
from app.domain.accounts.crypto import CredentialCrypto, CredentialDecryptionError
from app.domain.accounts.exceptions import UserTokenDisabledError, UserTokenError
from app.lib.discord import DiscordAccount, DiscordError, DiscordHTTP
lazy from app.config import AppConfig, DiscordConfig


class TokenState(msgspec.Struct, frozen=True, kw_only=True):
    """What the browser may know about a stored token: never the token."""

    configured: bool
    validation_status: TokenStatus | None = None
    updated_at: datetime | None = None


class CredentialService(SQLAlchemyAsyncRepositoryService[DiscordCredential]):
    """Encrypted Discord tokens, one per local user."""

    class Repo(SQLAlchemyAsyncRepository[DiscordCredential]):
        model_type = DiscordCredential

    repository_type = Repo


class DiscordAccounts:
    """The logged-in :class:`DiscordAccount` of each local user.

    Accounts are kept between requests so their caches are useful, and
    dropped after ``idle_timeout`` seconds without use, which also forgets
    the decrypted token.

    Parameters
    ----------
    http : DiscordHTTP
        The shared Discord client every account sends requests through.
    config : DiscordConfig
        Cache lifetimes and the idle timeout.
    """

    def __init__(self, http: DiscordHTTP, config: DiscordConfig) -> None:
        self.http = http
        self.config = config
        self._accounts: dict[int, DiscordAccount] = {}
        self._last_used: dict[int, float] = {}

    def get(self, user_id: int) -> DiscordAccount | None:
        """Return the user's account, if one is logged in."""
        account = self._accounts.get(user_id)
        if account is not None:
            self._last_used[user_id] = time.monotonic()
        return account

    def put(self, user_id: int, account: DiscordAccount) -> None:
        """Remember a freshly logged in account."""
        self._accounts[user_id] = account
        self._last_used[user_id] = time.monotonic()

    async def drop(self, user_id: int) -> None:
        """Forget the user's account and stop its background work."""
        self._last_used.pop(user_id, None)
        if (account := self._accounts.pop(user_id, None)) is not None:
            await account.close()

    async def drop_idle(self) -> int:
        """Drop accounts nobody used within the idle timeout.

        Returns
        -------
        int
            How many were dropped.
        """
        timeout = self.config.account_idle_timeout_seconds
        if timeout <= 0:
            return 0
        cutoff = time.monotonic() - timeout
        stale = [user_id for user_id, last in self._last_used.items() if last < cutoff]
        for user_id in stale:
            await self.drop(user_id)
        return len(stale)

    async def close(self) -> None:
        """Drop every account."""
        for user_id in list(self._accounts):
            await self.drop(user_id)


def _validate_token_format(token: str, config: AppConfig) -> str:
    """Check a token's basic shape, never echoing the value back."""
    token = token.strip()
    security = config.security
    if not (security.token_min_length <= len(token) <= security.token_max_length) or any(ch.isspace() for ch in token):
        raise UserTokenError("That does not look like a valid Discord token.")
    return token


class UserTokenService:
    """Everything that uses a user's Discord token goes through here.

    That makes ``enable_user_token_operations`` a real kill switch. Plaintext
    tokens only live in memory, briefly, and are never logged.

    Parameters
    ----------
    credentials : CredentialService
        The request's credential storage.
    accounts : DiscordAccounts
        The app-wide registry of logged-in accounts.
    crypto : CredentialCrypto
        Encrypts and decrypts tokens.
    config : AppConfig
        Feature switch and token shape limits.
    """

    def __init__(
        self,
        credentials: CredentialService,
        accounts: DiscordAccounts,
        crypto: CredentialCrypto,
        config: AppConfig,
    ) -> None:
        self._credentials = credentials
        self._accounts = accounts
        self._crypto = crypto
        self._config = config

    @property
    def enabled(self) -> bool:
        """Whether the user-token features are switched on."""
        return self._config.security.enable_user_token_operations

    async def _mark(self, credential: DiscordCredential, status: TokenStatus) -> None:
        credential.status = status
        credential.validated_at = datetime.now(UTC)
        await self._credentials.update(credential)

    async def _login(self, user_id: int, token: str) -> DiscordAccount:
        account = await DiscordAccount.login(self._accounts.http, token, self._accounts.config)
        await self._accounts.drop(user_id)
        self._accounts.put(user_id, account)
        return account

    async def account_for(self, user: User) -> DiscordAccount | None:
        """Return the user's logged-in Discord account.

        Logs in from the stored token when needed. Returns ``None`` when the
        feature is off, no token is stored, or the token no longer works
        (the credential's status records which).
        """
        if not self.enabled:
            return None
        if (account := self._accounts.get(user.id)) is not None:
            return account
        credential = await self._credentials.get_one_or_none(user_id=user.id)
        if credential is None:
            return None
        try:
            token = self._decrypt(credential)
        except CredentialDecryptionError:
            await self._mark(credential, TokenStatus.UNDECRYPTABLE)
            return None
        try:
            account = await self._login(user.id, token)
        except DiscordError:
            await self._mark(credential, TokenStatus.INVALID)
            return None
        finally:
            del token
        await self._mark(credential, TokenStatus.VALID)
        return account

    def _decrypt(self, credential: DiscordCredential) -> str:
        return self._crypto.decrypt(
            credential.encrypted_token, credential.nonce, credential.key_version, credential.user_id
        )

    async def get_status(self, user_id: int) -> TokenState:
        """Describe the stored token for the account page, without the token."""
        credential = await self._credentials.get_one_or_none(user_id=user_id)
        if credential is None:
            return TokenState(configured=False)
        return TokenState(
            configured=True,
            validation_status=credential.status,
            updated_at=credential.updated_at,
        )

    async def set_token(self, user: User, raw_token: str) -> TokenState:
        """Validate, encrypt and store the user's only token."""
        if not self.enabled:
            raise UserTokenDisabledError
        if await self._credentials.exists(user_id=user.id):
            raise UserTokenError("Remove the stored Discord token before adding a new one.")
        token = _validate_token_format(raw_token, self._config)

        try:
            account = await DiscordAccount.login(self._accounts.http, token, self._accounts.config, prefetch=False)
        except DiscordError as exc:
            raise UserTokenError("Discord rejected that token. Check it and try again.") from exc

        # The token must belong to the Discord account that signed in.
        if account.me.id != user.discord_id:
            raise UserTokenError(
                "That token belongs to a different Discord account than the one "
                "you logged in with. Use a token for your own account."
            )

        encrypted = self._crypto.encrypt(token, user.id)
        del token
        self._accounts.put(user.id, account)
        await self._credentials.create(
            DiscordCredential(
                user_id=user.id,
                encrypted_token=encrypted.ciphertext,
                nonce=encrypted.nonce,
                key_version=encrypted.key_version,
                status=TokenStatus.VALID,
                validated_at=datetime.now(UTC),
            )
        )
        return await self.get_status(user.id)

    async def delete_token(self, user_id: int) -> None:
        """Forget the user's token, in memory and in the database."""
        await self._accounts.drop(user_id)
        await self._credentials.delete_where(user_id=user_id)
