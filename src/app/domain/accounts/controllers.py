import logging
from typing import Any

from litestar import Controller, Request, delete, get, put
from litestar.exceptions import ClientException
from litestar.response import Response

from app.db.models import LegalDocument, User, UserSession
from app.domain.accounts.exceptions import UserTokenError
from app.domain.accounts.schemas import (
    AccountDeleted,
    AccountView,
    ExportedAccount,
    SessionInfo,
    TokenSubmission,
)
from app.domain.accounts.services import TokenState, UserTokenService
from app.domain.auth.cookies import clearing_cookie
from app.domain.auth.guards import require_user
from app.domain.legal.constants import PRIVACY_VERSION, TERMS_VERSION
from app.domain.profiles.services import IMAGE_FIELDS, GuildProfileService, ProfileService
from app.lib.rate_limit import check_rate_limit
lazy from app.config import AppConfig
lazy from app.domain.analytics.services import AnalyticsService
lazy from app.domain.auth.services import SessionService, UserService
lazy from app.domain.legal.services import LegalService

logger = logging.getLogger(__name__)


class AccountController(Controller):
    """The account: Discord token, sessions, export and deletion."""

    path = "/api"

    @get("/account", guards=(require_user,))
    async def account(
        self,
        auth_user: User,
        auth_session: UserSession,
        tokens: UserTokenService,
        sessions: SessionService,
    ) -> AccountView:
        """Return everything the account page shows."""
        return AccountView(
            token=await tokens.get_status(auth_user.id),
            token_operations_enabled=tokens.enabled,
            sessions=[SessionInfo.build(s, auth_session) for s in await sessions.list_for(auth_user.id)],
        )

    @put("/user-token", guards=(require_user,))
    async def put_token(
        self,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User,
        tokens: UserTokenService,
        legal: LegalService,
        analytics: AnalyticsService,
    ) -> TokenState:
        """Store the user's Discord token, once they've accepted the risk.

        The body is read by hand so its size is checked before parsing, and
        the token never ends up in a validation error.
        """
        check_rate_limit(request, "token_submit")
        if int(request.headers.get("content-length") or 0) > config.security.max_token_body_bytes:
            raise ClientException(detail="Request body too large.")
        try:
            submission = TokenSubmission.decode(await request.body())
        except ValueError:
            raise ClientException(detail="Send a token and accept the risk.") from None
        if not submission.accept_risk:
            raise ClientException(detail="Acknowledge the Terms of Service risk before storing a token.")
        try:
            state = await tokens.set_token(auth_user, submission.token)
        except UserTokenError as exc:
            raise ClientException(detail=str(exc)) from exc
        finally:
            del submission
        await legal.accept(auth_user.id, LegalDocument.TOKEN_DISCLOSURE)
        await analytics.record(config.analytics, auth_user.id, "user_token_configured")
        return state

    @delete("/user-token", guards=(require_user,), status_code=200)
    async def delete_token(
        self, config: AppConfig, auth_user: User, tokens: UserTokenService, analytics: AnalyticsService
    ) -> TokenState:
        """Forget the user's Discord token."""
        await tokens.delete_token(auth_user.id)
        await analytics.record(config.analytics, auth_user.id, "user_token_removed")
        return TokenState(configured=False)

    @delete("/account/sessions/{session_id:int}", guards=(require_user,), status_code=204)
    async def delete_session(
        self,
        session_id: int,
        config: AppConfig,
        auth_user: User,
        auth_session: UserSession,
        sessions: SessionService,
    ) -> Response[None]:
        """Revoke one of the user's active sessions."""
        await sessions.end_for(auth_user.id, session_id)
        response = Response(None, status_code=204)
        if session_id == auth_session.id:
            response.set_cookie(clearing_cookie(config.session))
        return response

    @delete("/account", guards=(require_user,), status_code=200)
    async def delete_account(
        self,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User,
        tokens: UserTokenService,
        users: UserService,
        analytics: AnalyticsService,
    ) -> Response[AccountDeleted]:
        """Delete the local account and everything it owns."""
        check_rate_limit(request, "account_delete")
        user_id = auth_user.id
        await analytics.record(
            config.analytics, user_id, "account_deleted", idempotency_key=f"account-delete:{user_id}"
        )
        await tokens.delete_token(user_id)
        # Sessions, credentials and snapshots go with it (ON DELETE CASCADE).
        await users.delete(user_id)
        logger.info("Deleted local user %s", user_id)
        response = Response(AccountDeleted())
        response.set_cookie(clearing_cookie(config.session))
        return response

    @get("/account/export", guards=(require_user,))
    async def export_account(
        self,
        config: AppConfig,
        auth_user: User,
        tokens: UserTokenService,
        profiles: ProfileService,
        guild_profiles: GuildProfileService,
        analytics: AnalyticsService,
    ) -> Response[ExportedAccount]:
        """Download everything the user owns, minus secrets, sessions and images."""
        await analytics.record(config.analytics, auth_user.id, "account_export_requested")
        status = await tokens.get_status(auth_user.id)
        hidden = {*IMAGE_FIELDS, "user_id"}
        export = ExportedAccount(
            account=auth_user.to_dict(exclude={"avatar_hash"}),
            global_snapshots=[p.to_dict(exclude=hidden) for p in await profiles.list_for(auth_user.id)],
            server_snapshots=[p.to_dict(exclude=hidden) for p in await guild_profiles.list_for(auth_user.id)],
            user_token={"configured": status.configured, "validation_status": status.validation_status},
            legal_acceptance={"terms_version": TERMS_VERSION, "privacy_version": PRIVACY_VERSION},
        )
        return Response(export, headers={"Content-Disposition": 'attachment; filename="profile-store-account.json"'})
