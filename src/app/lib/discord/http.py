import asyncio
import logging
from typing import Any, Final, Literal, Self, overload

import msgspec
from curl_cffi import CurlError
from curl_cffi.requests import AsyncSession

# Both are only needed once, at startup; importing discord.py-self is costly.
lazy import aiohttp
lazy from discord.tracking import HeadersContext

from app.lib.discord.errors import (
    DiscordHTTPError,
    DiscordUnavailableError,
    RateLimitedError,
)
lazy from app.config import DiscordConfig

API_HOST: Final = "discord.com"
API_VERSION: Final = 9
CDN_ROOT: Final = "https://cdn.discordapp.com"
type Method = Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
ALLOWED_METHODS: Final[tuple[Method, ...]] = ("GET", "POST", "PUT", "PATCH", "DELETE")
_METHODS: Final[dict[str, Method]] = {method: method for method in ALLOWED_METHODS}

logger = logging.getLogger(__name__)

_error_decoder = msgspec.json.Decoder()


class RawResponse(msgspec.Struct, frozen=True):
    """An undecoded API response, for the API console and the CLI."""

    status: int
    body: bytes
    rate_limit_remaining: str | None
    rate_limit_reset_after: str | None

    @property
    def ok(self) -> bool:
        """Whether the status is a 2xx or 3xx."""
        return 200 <= self.status < 400


def validate_endpoint(endpoint: str, api_version: int = API_VERSION) -> str:
    """Return the full API URL for a relative endpoint.

    Parameters
    ----------
    endpoint : str
        A path such as ``/users/@me``. Query strings go in ``params``.
    api_version : int
        The Discord API version to call.

    Returns
    -------
    str
        An ``https://discord.com/api/v{n}`` URL.

    Raises
    ------
    ValueError
        If the endpoint could point anywhere but Discord's API.
    """
    if not endpoint.startswith("/") or endpoint.startswith("//"):
        raise ValueError("Endpoint must be a path starting with a single '/', like /users/@me.")
    if any(ord(ch) < 0x20 for ch in endpoint) or "\\" in endpoint:
        raise ValueError("Endpoint contains invalid characters.")
    if "?" in endpoint or "#" in endpoint:
        raise ValueError("Put query parameters in the separate query field.")
    # curl resolves dot segments and Discord decodes escapes, so either could
    # turn an innocent-looking path into a different endpoint.
    segments = endpoint[1:].split("/")
    if any(segment in {".", ".."} for segment in segments) or "" in segments[:-1]:
        raise ValueError("Endpoint must not contain empty, '.' or '..' segments.")
    if any(escape in endpoint.casefold() for escape in ("%2e", "%2f", "%5c")):
        raise ValueError("Endpoint must not contain encoded dots or slashes.")
    if not 1 <= api_version <= 99:
        raise ValueError("Invalid Discord API version.")
    return f"https://{API_HOST}/api/v{api_version}{endpoint}"


class DiscordHTTP:
    """One connection pool for every user's Discord requests.

    Nothing here is tied to an account: each request carries the token it
    should be sent with, so serving another user costs no extra sockets,
    sessions or gateway connections. Requests look like they come from the
    Discord web client (headers and TLS fingerprint come from discord.py-self),
    which is what user-token traffic has to look like.

    Parameters
    ----------
    context : HeadersContext
        The browser identity to present.
    config : DiscordConfig
        Timeouts and rate-limit behaviour.
    """

    def __init__(self, context: HeadersContext, config: DiscordConfig) -> None:
        self._config = config
        self._session = AsyncSession(impersonate=context.impersonate, default_headers=False)
        self._headers = {
            **context.client_hints,
            "Accept": "*/*",
            "Accept-Language": "en-US,en;q=0.9",
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Origin": f"https://{API_HOST}",
            "Referer": f"https://{API_HOST}/channels/@me",
            "Sec-Fetch-Dest": "empty",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Site": "same-origin",
            "User-Agent": context.user_agent,
            "X-Discord-Locale": "en-US",
            "X-Super-Properties": context.encoded_super_properties,
        }

    @classmethod
    async def create(cls, config: DiscordConfig) -> Self:
        """Build a client, looking up the current web client build first.

        discord.py-self falls back to sane defaults when Discord's build
        info can't be fetched, so this doesn't fail when offline.
        """
        async with aiohttp.ClientSession() as session:
            context = await HeadersContext.default(session)
        return cls(context, config)

    async def close(self) -> None:
        """Close the shared connection pool."""
        await self._session.close()

    async def _send(
        self,
        token: str,
        method: Method,
        url: str,
        *,
        body: bytes | None,
        params: dict[str, str] | None,
    ) -> Any:
        headers = {**self._headers, "Authorization": token}
        if body is not None:
            headers["Content-Type"] = "application/json"
        try:
            return await self._session.request(
                method,
                url,
                headers=headers,
                data=body,
                params=params,
                timeout=self._config.request_timeout_seconds,
                # A redirect must never carry the token somewhere else.
                allow_redirects=False,
            )
        except CurlError as exc:
            raise DiscordUnavailableError from exc

    @overload
    async def request[T](
        self,
        token: str,
        method: Method,
        path: str,
        *,
        json: Any = None,
        params: dict[str, str] | None = None,
        type: type[T],
    ) -> T: ...

    @overload
    async def request(
        self,
        token: str,
        method: Method,
        path: str,
        *,
        json: Any = None,
        params: dict[str, str] | None = None,
    ) -> Any: ...

    async def request(
        self,
        token: str,
        method: Method,
        path: str,
        *,
        json: Any = None,
        params: dict[str, str] | None = None,
        type: Any = Any,  # noqa: A002 - mirrors msgspec's own argument name
    ) -> Any:
        """Call the API and decode the response.

        Parameters
        ----------
        token : str
            The user token to authenticate with.
        method : str
            The HTTP method.
        path : str
            A path under ``/api/v9``, such as ``/users/@me``.
        json : Any, optional
            A body to encode as JSON.
        params : dict of str to str, optional
            Query parameters.
        type : type, optional
            What to decode the response into. Unknown fields are ignored.

        Returns
        -------
        T
            The decoded response, or ``None`` for an empty one.

        Raises
        ------
        RateLimitedError
            If Discord asks us to wait longer than we're willing to.
        DiscordHTTPError
            For any other non-2xx response.
        DiscordUnavailableError
            If Discord couldn't be reached.
        """
        url = f"https://{API_HOST}/api/v{API_VERSION}{path}"
        body = msgspec.json.encode(json) if json is not None else None
        for attempt in range(2):
            response = await self._send(token, method, url, body=body, params=params)
            if response.status_code == 429:
                retry_after = _retry_after(response)
                if attempt == 0 and retry_after <= self._config.max_rate_limit_wait_seconds:
                    logger.debug("Rate limited on %s %s, retrying in %.2fs", method, path, retry_after)
                    await asyncio.sleep(retry_after)
                    continue
                raise RateLimitedError(retry_after)
            if response.status_code >= 400:
                err = _http_error(response)
                logger.warning(
                    "Discord %s %s returned %s (payload=%s): %s",
                    method,
                    path,
                    response.status_code,
                    _redact_payload(json),
                    err.message,
                )
                raise err
            if response.status_code == 204 or not response.content:
                return None
            return msgspec.json.decode(response.content, type=type)
        raise AssertionError("unreachable")

    async def raw(
        self,
        token: str,
        method: str,
        endpoint: str,
        *,
        body: bytes | None = None,
        params: list[tuple[str, str]] | None = None,
        api_version: int = API_VERSION,
    ) -> RawResponse:
        """Send a request as-is and return the response without decoding it.

        Used by the API console and the CLI. Errors are part of the result,
        not exceptions, because showing them is the point.

        Raises
        ------
        ValueError
            If the method or endpoint isn't allowed.
        DiscordUnavailableError
            If Discord couldn't be reached.
        """
        if (verb := _METHODS.get(method)) is None:
            raise ValueError("Unsupported HTTP method.")
        url = validate_endpoint(endpoint, api_version)
        response = await self._send(token, verb, url, body=body, params=dict(params or ()))
        return RawResponse(
            status=response.status_code,
            body=response.content,
            rate_limit_remaining=response.headers.get("X-RateLimit-Remaining"),
            rate_limit_reset_after=response.headers.get("X-RateLimit-Reset-After"),
        )

    async def read_cdn(self, url: str) -> bytes | None:
        """Download a CDN asset, or ``None`` if it can't be fetched."""
        if not url.startswith(f"{CDN_ROOT}/"):
            raise ValueError("Only Discord CDN URLs can be read.")
        try:
            response = await self._session.get(
                url,
                headers={"User-Agent": self._headers["User-Agent"]},
                timeout=self._config.request_timeout_seconds,
            )
        except CurlError:
            logger.warning("Couldn't reach the Discord CDN for %s", url)
            return None
        return response.content if response.status_code == 200 else None


def _retry_after(response: Any) -> float:
    try:
        return float(_error_decoder.decode(response.content)["retry_after"])
    except msgspec.DecodeError, KeyError, TypeError, ValueError:
        return float(response.headers.get("Retry-After") or 60)


def _redact_payload(payload: Any) -> Any:
    """Summarize a JSON payload for logs without dumping base64 image data."""
    if not isinstance(payload, dict):
        return payload
    out: dict[str, Any] = {}
    for key, value in payload.items():
        if isinstance(value, str) and value.startswith("data:"):
            out[key] = f"<data-uri {len(value)} chars>"
        else:
            out[key] = value
    return out


def _http_error(response: Any) -> DiscordHTTPError:
    code, message = 0, response.reason or "Discord request failed"
    errors: dict[str, Any] | None = None
    try:
        data = _error_decoder.decode(response.content)
    except msgspec.DecodeError:
        data = None
    if isinstance(data, dict):
        code = int(data.get("code") or 0)
        message = str(data.get("message") or message)
        if isinstance(raw_errors := data.get("errors"), dict):
            errors = raw_errors
            message = f"{message}: {msgspec.json.encode(raw_errors).decode()}"
    return DiscordHTTPError(response.status_code, code, message, errors=errors)
