import hashlib
import hmac
import secrets
import time
from datetime import UTC, datetime, timedelta

from advanced_alchemy.repository import SQLAlchemyAsyncRepository
from advanced_alchemy.service import SQLAlchemyAsyncRepositoryService
from sqlalchemy import delete

from app.db.models import User, UserSession
lazy from app.config import SessionConfig

SESSION_TOKEN_BYTES = 32  # 256 bits of entropy


def hash_session_token(raw_token: str) -> str:
    """Hash a session token into the SHA-256 hex digest that's stored instead."""
    return hashlib.sha256(raw_token.encode()).hexdigest()


class UserService(SQLAlchemyAsyncRepositoryService[User]):
    """Local accounts, keyed by Discord id."""

    class Repo(SQLAlchemyAsyncRepository[User]):
        model_type = User

    repository_type = Repo

    async def record_login(
        self,
        *,
        discord_id: str,
        username: str,
        global_name: str | None,
        avatar_hash: str | None,
    ) -> tuple[User, bool]:
        """Create or refresh the local user for a Discord identity.

        Returns
        -------
        tuple of (User, bool)
            The user, and whether it was just created.
        """
        now = datetime.now(UTC)
        user = await self.get_one_or_none(discord_id=discord_id)
        if user is None:
            user = await self.create(
                User(
                    discord_id=discord_id,
                    username=username,
                    global_name=global_name,
                    avatar_hash=avatar_hash,
                    last_login_at=now,
                )
            )
            return user, True
        user.username = username
        user.global_name = global_name
        user.avatar_hash = avatar_hash
        user.last_login_at = now
        return await self.update(user), False


class SessionService(SQLAlchemyAsyncRepositoryService[UserSession]):
    """Browser sessions. Only token hashes are stored."""

    class Repo(SQLAlchemyAsyncRepository[UserSession]):
        model_type = UserSession

    repository_type = Repo

    async def start(self, user_id: int, config: SessionConfig) -> str:
        """Create a session and return its raw token.

        Only the hash is stored; the raw value only ever goes to the browser.
        """
        raw_token = secrets.token_urlsafe(SESSION_TOKEN_BYTES)
        now = datetime.now(UTC)
        await self.create(
            UserSession(
                user_id=user_id,
                token_hash=hash_session_token(raw_token),
                expires_at=now + timedelta(seconds=config.max_age_seconds),
                last_used_at=now,
            )
        )
        return raw_token

    async def resolve(self, raw_token: str | None, config: SessionConfig) -> UserSession | None:
        """Find the live session, with its user, for a raw token.

        Returns ``None`` when the token is missing, unknown or expired. The
        last-used time is written back at most once per throttle window.
        """
        if not raw_token:
            return None
        session = await self.get_one_or_none(token_hash=hash_session_token(raw_token))
        now = datetime.now(UTC)
        if session is None or session.expires_at <= now:
            return None
        if (now - session.last_used_at).total_seconds() > config.last_used_throttle_seconds:
            session.last_used_at = now
            await self.update(session)
        return session

    async def end(self, raw_token: str | None) -> None:
        """Delete the session behind a raw token, if there is one."""
        if raw_token:
            await self.repository.session.execute(
                delete(UserSession).where(UserSession.token_hash == hash_session_token(raw_token))
            )

    async def end_for(self, user_id: int, session_id: int) -> None:
        """Delete one of a user's sessions; other users' ids are ignored."""
        await self.repository.session.execute(
            delete(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id)
        )

    async def end_all(self, user_id: int) -> None:
        """Delete every session of a user."""
        await self.repository.session.execute(delete(UserSession).where(UserSession.user_id == user_id))

    async def list_for(self, user_id: int) -> list[UserSession]:
        """List the user's unexpired sessions, newest first."""
        return list(
            await self.list(
                UserSession.user_id == user_id,
                UserSession.expires_at > datetime.now(UTC),
                order_by=UserSession.created_at.desc(),
            )
        )

    async def delete_expired(self) -> None:
        """Delete every expired session."""
        await self.repository.session.execute(delete(UserSession).where(UserSession.expires_at <= datetime.now(UTC)))


class OAuthStateStore:
    """Short-lived, single-use OAuth2 ``state`` values, kept in memory.

    Parameters
    ----------
    ttl_seconds : int
        How long a login attempt may take.
    """

    def __init__(self, ttl_seconds: int) -> None:
        self._ttl = ttl_seconds
        self._states: dict[str, float] = {}

    def issue(self) -> str:
        """Create a state for a new login attempt."""
        self._prune()
        state = secrets.token_urlsafe(32)
        self._states[state] = time.monotonic() + self._ttl
        return state

    def consume(self, state: str | None) -> bool:
        """Check a callback's state and use it up.

        Compared in constant time. A state only ever works once.
        """
        self._prune()
        if not state:
            return False
        for stored in list(self._states):
            if hmac.compare_digest(stored, state):
                return time.monotonic() <= self._states.pop(stored)
        return False

    def _prune(self) -> None:
        now = time.monotonic()
        for key in [key for key, expiry in self._states.items() if expiry < now]:
            del self._states[key]
