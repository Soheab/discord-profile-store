from __future__ import annotations

from typing import Any

import msgspec
lazy from litestar.testing import AsyncTestClient

from tests.conftest import ALLOWED_ORIGIN, do_login


async def test_bad_origin_rejected_on_state_changing_routes(
    client: AsyncTestClient[Any],
) -> None:
    await do_login(client)
    response = await client.post(
        "/auth/logout",
        headers={"origin": "https://evil.example"},
        follow_redirects=False,
    )
    assert response.status_code == 403
    # Session untouched.
    assert (await client.get("/api/session")).json()["user"] is not None


async def test_missing_origin_and_referer_rejected(
    client: AsyncTestClient[Any],
) -> None:
    await do_login(client)
    response = await client.post("/auth/logout", follow_redirects=False)
    assert response.status_code == 403


async def test_allowed_origin_accepted(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    response = await client.post("/auth/logout", headers={"origin": ALLOWED_ORIGIN}, follow_redirects=False)
    assert response.status_code < 400


async def test_referer_fallback(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    response = await client.post(
        "/auth/logout",
        headers={"referer": f"{ALLOWED_ORIGIN}/accounts"},
        follow_redirects=False,
    )
    assert response.status_code < 400


async def test_get_requests_unaffected(client: AsyncTestClient[Any]) -> None:
    assert (await client.get("/about")).status_code == 200


async def test_cors_disallows_unknown_credentialed_origin(
    client: AsyncTestClient[Any],
) -> None:
    response = await client.options(
        "/api/session",
        headers={
            "origin": "https://evil.example",
            "access-control-request-method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") != "https://evil.example"
    assert response.headers.get("access-control-allow-origin") != "*"


async def test_profile_write_rate_limit(client: AsyncTestClient[Any]) -> None:
    """The configured profile-write limit returns 429 once exceeded."""
    from app.config import RateLimitConfig

    await do_login(client)
    config = client.app.state.config
    client.app.state.config = msgspec.structs.replace(
        config, rate_limits=RateLimitConfig(profile_write_limit=1, profile_write_window_seconds=60)
    )
    first = await client.delete(
        "/api/profiles/999",
        headers={"origin": ALLOWED_ORIGIN},
        follow_redirects=False,
    )
    assert first.status_code < 429
    second = await client.delete(
        "/api/profiles/999",
        headers={"origin": ALLOWED_ORIGIN},
        follow_redirects=False,
    )
    assert second.status_code == 429
