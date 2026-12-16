from typing import Any

from litestar.exceptions import NotAuthorizedException
lazy from litestar.connection import ASGIConnection
lazy from litestar.handlers.base import BaseRouteHandler

from app.db import request_session
from app.domain.auth.services import SessionService
lazy from app.config import AppConfig
lazy from app.db.models import UserSession

_CACHE_KEY = "auth_session"


async def resolve_session(
    connection: ASGIConnection[Any, Any, Any, Any],
) -> UserSession | None:
    """Resolve the request's session, with its user, once per request."""
    state = connection.scope.setdefault("state", {})
    if _CACHE_KEY not in state:
        config: AppConfig = connection.app.state.config
        sessions = SessionService(session=request_session(connection))
        state[_CACHE_KEY] = await sessions.resolve(connection.cookies.get(config.session.cookie_name), config.session)
    return state[_CACHE_KEY]


async def require_user(connection: ASGIConnection[Any, Any, Any, Any], _: BaseRouteHandler) -> None:
    """Guard: reject requests without a live session with 401."""
    if await resolve_session(connection) is None:
        raise NotAuthorizedException(detail="Authentication required.")
