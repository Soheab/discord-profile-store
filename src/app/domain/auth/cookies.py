from litestar.datastructures import Cookie

lazy from app.config import SessionConfig


def session_cookie(config: SessionConfig, raw_token: str) -> Cookie:
    """Build the HttpOnly cookie carrying a session token."""
    return Cookie(
        key=config.cookie_name,
        value=raw_token,
        max_age=config.max_age_seconds,
        httponly=True,
        secure=config.secure,
        samesite="lax",
        path="/",
        # No Domain: required for __Host- cookies.
    )


def clearing_cookie(config: SessionConfig) -> Cookie:
    """Build a cookie that removes the session cookie from the browser."""
    return Cookie(
        key=config.cookie_name,
        value="",
        max_age=0,
        httponly=True,
        secure=config.secure,
        samesite="lax",
        path="/",
    )
