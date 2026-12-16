from typing import Any, cast

import pytest
from discord.tracking import HeadersContext

from app.config import DiscordConfig
from app.lib.discord import DiscordHTTP
from app.lib.discord.http import validate_endpoint

# Captured before conftest's offline fixture replaces it.
REAL_SEND = DiscordHTTP._send
REAL_READ_CDN = DiscordHTTP.read_cdn


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://evil.example/steal",
        "//evil.example/steal",
        "/users/@me?x=1",
        "/users/@me#x",
        "/users\\@me",
        "/users/@me\r\nX-Test: bad",
    ],
)
def test_ambiguous_or_non_relative_endpoints_rejected(endpoint: str) -> None:
    with pytest.raises(ValueError, match=r"Endpoint|query"):
        validate_endpoint(endpoint)


def test_endpoints_always_target_discord() -> None:
    assert validate_endpoint("/users/@me") == "https://discord.com/api/v9/users/@me"


class RecordingSession:
    def __init__(self) -> None:
        self.calls: list[dict[str, Any]] = []

    async def request(self, method: str, url: str, **kwargs: Any) -> Any:
        self.calls.append({"method": method, "url": url, **kwargs})
        return None


@pytest.fixture
def recorded() -> tuple[DiscordHTTP, RecordingSession]:
    context = HeadersContext(
        super_properties={"browser_user_agent": "tests", "client_build_number": 1}, browser_major_version=136
    )
    http = DiscordHTTP(context, DiscordConfig())
    session = RecordingSession()
    http._session = cast("Any", session)
    return http, session


async def test_requests_never_follow_redirects(recorded: tuple[DiscordHTTP, RecordingSession]) -> None:
    http, session = recorded
    await REAL_SEND(http, "secret", "GET", "https://discord.com/api/v9/users/@me", body=None, params=None)
    (call,) = session.calls
    # A redirect would carry the Authorization header to another host.
    assert call["allow_redirects"] is False
    assert call["headers"]["Authorization"] == "secret"


async def test_raw_rejects_unknown_methods_before_sending(recorded: tuple[DiscordHTTP, RecordingSession]) -> None:
    http, session = recorded
    with pytest.raises(ValueError, match="method"):
        await http.raw("secret", "TRACE", "/users/@me")
    assert session.calls == []


async def test_cdn_reads_refuse_other_hosts(recorded: tuple[DiscordHTTP, RecordingSession]) -> None:
    http, _ = recorded
    with pytest.raises(ValueError, match="CDN"):
        await REAL_READ_CDN(http, "https://evil.example/a.png")
