import time
from typing import Any, Literal

from litestar.exceptions import HTTPException
lazy from litestar.connection import ASGIConnection

lazy from app.config import RateLimitConfig

type Bucket = Literal[
    "login", "callback", "token_submit", "account_delete", "profile_apply", "profile_write", "analytics"
]


class RateLimiter:
    """An in-memory sliding-window limiter.

    Client addresses only live in memory here; they're never stored.
    """

    def __init__(self) -> None:
        self._hits: dict[str, list[float]] = {}

    def allow(self, key: str, *, limit: int, window_seconds: float) -> bool:
        """Record a hit for ``key`` unless it's already at ``limit``.

        Returns
        -------
        bool
            Whether the hit was allowed.
        """
        now = time.monotonic()
        hits = [t for t in self._hits.get(key, ()) if now - t < window_seconds]
        allowed = len(hits) < limit
        if allowed:
            hits.append(now)
        self._hits[key] = hits
        return allowed


def check_rate_limit(connection: ASGIConnection[Any, Any, Any, Any], bucket: Bucket) -> None:
    """Count a request against a bucket from ``[rate_limits]``.

    Parameters
    ----------
    connection : ASGIConnection
        The request; its client address is the key.
    bucket : Bucket
        Which ``<bucket>_limit`` / ``<bucket>_window_seconds`` pair applies.

    Raises
    ------
    HTTPException
        429 when the client is over the limit.
    """
    state = connection.app.state
    limits: RateLimitConfig = state.config.rate_limits
    limiter: RateLimiter = state.rate_limiter
    client = connection.client.host if connection.client else "unknown"
    if not limiter.allow(
        f"{bucket}:{client}",
        limit=getattr(limits, f"{bucket}_limit"),
        window_seconds=getattr(limits, f"{bucket}_window_seconds"),
    ):
        raise HTTPException(status_code=429, detail="Too many requests. Slow down.")
