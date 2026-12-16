import logging
from typing import Any

from litestar import Controller, Request, Response, get, post
from litestar.exceptions import PermissionDeniedException
from litestar.response import Redirect
lazy from litestar.datastructures import State
lazy from oauthcord import Client as OAuthClient

from app.domain.auth.cookies import clearing_cookie, session_cookie
from app.domain.auth.guards import require_user
from app.lib.rate_limit import check_rate_limit
lazy from app.config import AppConfig
lazy from app.db.models import User
lazy from app.domain.analytics.services import AnalyticsService
lazy from app.domain.auth.services import OAuthStateStore, SessionService, UserService
lazy from app.domain.legal.services import LegalService
lazy from app.domain.servers.services import UserGuildService

logger = logging.getLogger(__name__)


class AuthController(Controller):
    """Discord OAuth2 sign-in.

    The OAuth2 tokens only live inside the callback, to identify the user
    and read their server list. They're never stored, sent to the browser
    or used as the session.
    """

    path = "/auth"

    @get("/login")
    async def login(self, request: Request[Any, Any, Any], state: State) -> Redirect:
        """Send the browser to Discord's consent screen."""
        check_rate_limit(request, "login")
        oauth_states: OAuthStateStore = state.oauth_states
        oauth_client: OAuthClient = state.oauth_client
        return Redirect(path=oauth_client.get_authorization_url(state=oauth_states.issue()))

    @get("/callback")
    async def callback(
        self,
        request: Request[Any, Any, Any],
        state: State,
        config: AppConfig,
        users: UserService,
        sessions: SessionService,
        user_guilds: UserGuildService,
        legal: LegalService,
        analytics: AnalyticsService,
    ) -> Redirect:
        """Finish sign-in: identify the user, start a session, save their servers."""
        check_rate_limit(request, "callback")
        params = request.query_params
        if params.get("error"):
            # Never log or echo the callback query string.
            logger.info("OAuth2 callback returned an error from Discord")
            raise PermissionDeniedException(detail="Discord authorization failed.")
        oauth_states: OAuthStateStore = state.oauth_states
        if not oauth_states.consume(params.get("state")):
            logger.info("OAuth2 callback rejected: bad state")
            raise PermissionDeniedException(detail="Invalid or expired login state.")
        if not (code := params.get("code")):
            raise PermissionDeniedException(detail="Missing authorization code.")

        oauth_client: OAuthClient = state.oauth_client
        try:
            oauth_session = await oauth_client.exchange_token(code)
        except Exception as exc:
            logger.warning("OAuth2 exchange failed: %s", type(exc).__name__)
            raise PermissionDeniedException(detail="Discord login failed.") from exc

        try:
            try:
                # Only identity fields are needed, and the raw payload avoids
                # oauthcord's model choking on profile fields it doesn't know.
                identity = await oauth_session.http.get_current_user(oauth_session.token)
            except Exception as exc:
                logger.warning("OAuth2 identity lookup failed: %s", type(exc).__name__)
                raise PermissionDeniedException(detail="Discord login failed.") from exc
            user, created = await users.record_login(
                discord_id=str(identity["id"]),
                username=identity["username"],
                global_name=identity.get("global_name"),
                avatar_hash=identity.get("avatar"),
            )
            try:
                guilds = await oauth_session.get_current_user_guilds()
            except Exception as exc:
                logger.info("Couldn't fetch the OAuth2 server list: %s", type(exc).__name__)
            else:
                await user_guilds.replace_for(
                    user.id,
                    ({"id": str(g.id), "name": g.name, "icon_hash": g.icon.key if g.icon else None} for g in guilds),
                )
        finally:
            await oauth_session.close()
            del oauth_session

        # Replace whatever session this browser already had.
        await sessions.end(request.cookies.get(config.session.cookie_name))
        raw_token = await sessions.start(user.id, config.session)
        await analytics.record(config.analytics, user.id, "user_registered" if created else "user_logged_in")
        logger.info("OAuth2 login for local user %s", user.id)

        # A fixed local destination; nothing user-supplied is redirected to.
        accepted = await legal.has_accepted_current(user.id)
        destination = config.session.post_login_redirect if accepted else "/legal/accept"
        response = Redirect(path=f"{config.app.base_path}{destination}")
        response.set_cookie(session_cookie(config.session, raw_token))
        return response

    @post("/logout", status_code=204)
    async def logout(
        self,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User | None,
        sessions: SessionService,
        analytics: AnalyticsService,
    ) -> Response[None]:
        """End this browser's session."""
        if auth_user is not None:
            await analytics.record(config.analytics, auth_user.id, "user_logged_out")
        await sessions.end(request.cookies.get(config.session.cookie_name))
        response = Response(None, status_code=204)
        response.set_cookie(clearing_cookie(config.session))
        return response

    @post("/logout-all", status_code=204, guards=(require_user,))
    async def logout_all(self, config: AppConfig, auth_user: User, sessions: SessionService) -> Response[None]:
        """End every session of the user, on every device."""
        await sessions.end_all(auth_user.id)
        response = Response(None, status_code=204)
        response.set_cookie(clearing_cookie(config.session))
        return response
