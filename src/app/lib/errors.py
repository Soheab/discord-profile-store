import logging
from typing import Any

from litestar import Request, Response
from litestar.exceptions import HTTPException
from litestar.status_codes import (
    HTTP_400_BAD_REQUEST,
    HTTP_409_CONFLICT,
    HTTP_429_TOO_MANY_REQUESTS,
    HTTP_502_BAD_GATEWAY,
    HTTP_503_SERVICE_UNAVAILABLE,
)
lazy from litestar.types import ExceptionHandlersMap

from app.domain.profiles.exceptions import ProfileLimitError
from app.lib.discord.errors import DiscordError, DiscordHTTPError, DiscordUnavailableError, RateLimitedError

logger = logging.getLogger(__name__)


class TokenRequiredError(HTTPException):
    """The request needs a working Discord token and none is stored."""

    status_code = HTTP_409_CONFLICT
    detail = "Store a working Discord token on the account page first."


def _error(status: int, detail: str, *, code: str, headers: dict[str, str] | None = None) -> Response[Any]:
    return Response(
        {"status_code": status, "detail": detail, "code": code},
        status_code=status,
        headers=headers,
    )


def discord_error_handler(request: Request[Any, Any, Any], exc: Exception) -> Response[Any]:
    """Turn a failed Discord call into an error the page can show as-is.

    Discord's own 4xx means the edit was rejected (a 400 for us); anything
    else is Discord being unreachable or broken.
    """
    if isinstance(exc, RateLimitedError):
        return _error(
            HTTP_429_TOO_MANY_REQUESTS,
            exc.user_message,
            code="discord_rate_limited",
            headers={"Retry-After": str(max(1, round(exc.retry_after)))},
        )
    if isinstance(exc, DiscordUnavailableError):
        return _error(HTTP_503_SERVICE_UNAVAILABLE, exc.user_message, code="discord_unavailable")
    if isinstance(exc, DiscordHTTPError) and 400 <= exc.status < 500:
        logger.warning("400 on %s %s: %s", request.method, request.url.path, exc.message, exc_info=exc)
        return _error(HTTP_400_BAD_REQUEST, exc.user_message, code="discord_rejected")
    message = exc.user_message if isinstance(exc, DiscordError) else "Discord request failed."
    logger.warning("502 on %s %s: %s", request.method, request.url.path, message, exc_info=exc)
    return _error(HTTP_502_BAD_GATEWAY, message, code="discord_error")


def limit_error_handler(_: Request[Any, Any, Any], exc: Exception) -> Response[Any]:
    """Refuse a save past the configured snapshot limits with a 409."""
    return _error(HTTP_409_CONFLICT, str(exc), code="profile_limit")


EXCEPTION_HANDLERS: ExceptionHandlersMap = {
    DiscordError: discord_error_handler,
    ProfileLimitError: limit_error_handler,
}
"""Registered on the app; everything else uses Litestar's defaults."""
