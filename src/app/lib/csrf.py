from typing import Any
lazy from collections.abc import Iterable

from litestar.exceptions import PermissionDeniedException
lazy from litestar import Request

lazy from app.config import AppConfig

SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def enforce_csrf(request: Request[Any, Any, Any], allowed_origins: Iterable[str]) -> None:
    """Reject state-changing requests from other sites.

    Checks ``Origin``, falling back to ``Referer``. The session cookie's
    ``SameSite=Lax`` is a second layer, not the only one.

    Raises
    ------
    PermissionDeniedException
        If the request doesn't come from an allowed origin.
    """
    if request.method in SAFE_METHODS:
        return
    allowed = tuple(allowed_origins)
    if origin := request.headers.get("origin"):
        if origin.rstrip("/") in allowed:
            return
        raise PermissionDeniedException(detail="Origin not allowed.")
    referer = request.headers.get("referer")
    if referer and any(referer == o or referer.startswith(f"{o}/") for o in allowed):
        return
    raise PermissionDeniedException(detail="Missing or invalid request origin.")


async def csrf_before_request(request: Request[Any, Any, Any]) -> None:
    """``before_request`` hook applying :func:`enforce_csrf` to every route."""
    config: AppConfig = request.app.state.config
    enforce_csrf(request, config.security.allowed_origins)
