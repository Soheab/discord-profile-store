import contextlib
import urllib.parse
from typing import Annotated, Any

import msgspec
from litestar import Controller, post
from litestar.exceptions import ClientException, NotFoundException
lazy from litestar.connection import ASGIConnection
lazy from litestar.handlers.base import BaseRouteHandler

from app.domain.api_console.policy import check_console_request, redact_body
from app.domain.auth.guards import require_user
lazy from app.lib.discord import DiscordAccount
lazy from app.lib.discord.http import RawResponse


class ConsoleRequest(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``POST /api/console``. Only GET requests are ever sent."""

    endpoint: Annotated[str, msgspec.Meta(min_length=1, max_length=512)]
    query: Annotated[str, msgspec.Meta(max_length=2048)] = ""


class ConsoleResult(msgspec.Struct, frozen=True, kw_only=True):
    """A response, ready to show."""

    status: int
    ok: bool
    text: str
    rate_limit_remaining: str | None
    rate_limit_reset: str | None

    @classmethod
    def build(cls, response: RawResponse) -> ConsoleResult:
        """Redact secrets, then pretty-print JSON bodies."""
        body = redact_body(response.body)
        text = body.decode("utf-8", errors="replace")
        with contextlib.suppress(msgspec.DecodeError):
            text = msgspec.json.format(body, indent=2).decode()
        return cls(
            status=response.status,
            ok=response.ok,
            text=text,
            rate_limit_remaining=response.rate_limit_remaining,
            rate_limit_reset=response.rate_limit_reset_after,
        )


async def require_console_enabled(connection: ASGIConnection[Any, Any, Any], _: BaseRouteHandler) -> None:
    """Reject disabled console requests before resolving Discord credentials."""
    if not connection.app.state.config.security.enable_api_console:
        raise NotFoundException


class ApiConsoleController(Controller):
    """Look at raw Discord API responses for your own account, read-only."""

    path = "/api/console"
    guards = (require_console_enabled, require_user)

    @post(status_code=200)
    async def run(self, data: ConsoleRequest, discord: DiscordAccount) -> ConsoleResult:
        """Send one GET request as the user and return the redacted response."""
        try:
            check_console_request("GET", data.endpoint)
            params = urllib.parse.parse_qsl(data.query)
        except ValueError as exc:
            raise ClientException(detail=str(exc)) from exc
        return ConsoleResult.build(await discord.inspect(data.endpoint, params))
