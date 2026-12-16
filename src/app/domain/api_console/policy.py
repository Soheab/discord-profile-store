from typing import Any, Final

import msgspec

from app.lib.discord.http import validate_endpoint

CONSOLE_METHODS: Final = ("GET",)
"""The only method the console sends."""

BLOCKED_PREFIXES: Final = (
    "/applications",
    "/auth",
    "/connections",
    "/oauth2",
    "/users/@me/billing",
    "/users/@me/connections",
    "/users/@me/devices",
    "/users/@me/harvest",
    "/users/@me/mfa",
    "/users/@me/remote-auth",
    "/users/@me/sessions",
)
"""Areas that hand out or manage credentials, so the console never calls them.

The console is read-only already, but these can still return secrets on a
GET (third-party access tokens, data export links, session lists).
"""

SECRET_KEYS: Final = frozenset(
    {
        "access_token",
        "backup_codes",
        "client_secret",
        "encrypted_token",
        "fingerprint",
        "handshake_token",
        "password",
        "refresh_token",
        "secret",
        "ticket",
        "token",
        "totp_secret",
    }
)
"""JSON keys whose values are replaced before a response is shown."""

REDACTED: Final = "[redacted]"


def check_console_request(method: str, endpoint: str) -> None:
    """Refuse anything but a plain GET of a non-sensitive endpoint.

    Writes are refused outright: several of them mint new credentials
    (remote auth, OAuth2 authorization, MFA), and the app's own pages
    already cover every edit it supports.

    Parameters
    ----------
    method : str
        The requested HTTP method.
    endpoint : str
        The requested path.

    Raises
    ------
    ValueError
        With a message to show the user.
    """
    if method not in CONSOLE_METHODS:
        raise ValueError("The console is read-only: only GET requests are allowed.")
    validate_endpoint(endpoint)
    if "%" in endpoint:
        raise ValueError("Percent-escapes aren't allowed in console endpoints.")
    path = endpoint.casefold()
    if any(path == prefix or path.startswith(f"{prefix}/") for prefix in BLOCKED_PREFIXES):
        raise ValueError("That endpoint deals with credentials, so the console won't call it.")


def redact(value: Any) -> Any:
    """Replace the values of secret-looking keys, at any depth.

    Parameters
    ----------
    value : Any
        Decoded JSON.

    Returns
    -------
    Any
        A copy with every value under a :data:`SECRET_KEYS` key replaced.
    """
    if isinstance(value, dict):
        return {key: REDACTED if str(key).casefold() in SECRET_KEYS else redact(item) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def redact_body(body: bytes) -> bytes:
    """Redact a JSON response body; anything that isn't JSON is dropped."""
    if not body:
        return body
    try:
        return msgspec.json.encode(redact(msgspec.json.decode(body)))
    except msgspec.DecodeError:
        return b"(non-JSON response hidden)"
