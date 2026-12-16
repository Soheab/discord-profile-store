from datetime import datetime
from typing import Any

import msgspec

from app.db.models import TokenStatus, User, UserSession
lazy from app.domain.accounts.services import TokenState


class Me(msgspec.Struct, frozen=True, kw_only=True):
    """The signed-in user information returned by the session endpoint."""

    id: int
    discord_id: str
    username: str
    display_name: str
    avatar_url: str
    user_token_configured: bool

    @classmethod
    def build(cls, user: User, *, token_configured: bool) -> Me:
        """Build the payload from a user row."""
        return cls(
            id=user.id,
            discord_id=user.discord_id,
            username=user.username,
            display_name=user.display_name,
            avatar_url=user.avatar_url,
            user_token_configured=token_configured,
        )


class SessionInfo(msgspec.Struct, frozen=True, kw_only=True):
    """A session as listed to its owner. The token hash is never included."""

    id: int
    created_at: datetime
    last_used_at: datetime
    expires_at: datetime
    current: bool

    @classmethod
    def build(cls, session: UserSession, current: UserSession | None) -> SessionInfo:
        """Build the entry, flagging the session making this request."""
        return cls(
            id=session.id,
            created_at=session.created_at,
            last_used_at=session.last_used_at,
            expires_at=session.expires_at,
            current=current is not None and session.id == current.id,
        )


class TokenSubmission(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``PUT /api/user-token`` body."""

    token: str
    accept_risk: bool = False

    def __repr__(self) -> str:
        return f"TokenSubmission(token=<hidden>, accept_risk={self.accept_risk})"

    @classmethod
    def decode(cls, body: bytes) -> TokenSubmission:
        """Parse the body without ever echoing it in an error.

        Raises
        ------
        ValueError
            If it isn't a valid submission.
        """
        try:
            return _token_decoder.decode(body)
        except msgspec.MsgspecError:
            raise ValueError("Invalid token submission.") from None


_token_decoder = msgspec.json.Decoder(TokenSubmission)


class AccountView(msgspec.Struct, frozen=True, kw_only=True):
    """``GET /api/account``."""

    token: TokenState
    token_operations_enabled: bool
    sessions: list[SessionInfo]


class AccountDeleted(msgspec.Struct, frozen=True):
    """``DELETE /api/account`` response."""

    deleted: bool = True


class ExportedAccount(msgspec.Struct, frozen=True, kw_only=True):
    """Everything portable the user owns. No secrets, sessions or images."""

    account: dict[str, Any]
    global_snapshots: list[dict[str, Any]]
    server_snapshots: list[dict[str, Any]]
    user_token: dict[str, TokenStatus | bool | None]
    legal_acceptance: dict[str, str]
