from __future__ import annotations

from typing import Any
from urllib.parse import parse_qs, urlparse

lazy from litestar.testing import AsyncTestClient

from tests.conftest import FakeOAuthClient, db_rows, do_login


async def test_login_redirects_to_discord_with_state(
    client: AsyncTestClient[Any],
) -> None:
    response = await client.get("/auth/login", follow_redirects=False)
    location = response.headers["location"]
    assert location.startswith("https://discord.com/oauth2/authorize")
    state = parse_qs(urlparse(location).query)["state"][0]
    assert len(state) >= 32


async def test_successful_callback_creates_user_and_session(
    client: AsyncTestClient[Any],
) -> None:
    await do_login(client)
    me = await client.get("/api/session")
    assert me.status_code == 200
    data = me.json()["user"]
    assert data["discord_id"] == "111"
    assert data["username"] == "tester"
    assert data["user_token_configured"] is False
    # OAuth tokens are discarded: the session object was closed.
    fake: FakeOAuthClient = client.app.state.oauth_client
    assert fake.last_session is not None
    assert fake.last_session.closed


async def test_session_user_payload_contains_no_secrets(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    data = (await client.get("/api/session")).json()["user"]
    for forbidden in (
        "token",
        "token_hash",
        "access_token",
        "refresh_token",
        "nonce",
        "key",
    ):
        assert forbidden not in data


async def test_invalid_state_rejected(client: AsyncTestClient[Any]) -> None:
    response = await client.get(
        "/auth/callback",
        params={"code": "x", "state": "not-a-real-state"},
        follow_redirects=False,
    )
    assert response.status_code == 403


async def test_missing_state_rejected(client: AsyncTestClient[Any]) -> None:
    response = await client.get("/auth/callback", params={"code": "x"}, follow_redirects=False)
    assert response.status_code == 403


async def test_reused_state_rejected(client: AsyncTestClient[Any]) -> None:
    login = await client.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    first = await client.get("/auth/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert first.status_code < 400
    second = await client.get("/auth/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert second.status_code == 403


async def test_expired_state_rejected(client: AsyncTestClient[Any]) -> None:
    from app.domain.auth.services import OAuthStateStore

    client.app.state.oauth_states = OAuthStateStore(ttl_seconds=-1)
    login = await client.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    response = await client.get("/auth/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert response.status_code == 403


async def test_missing_code_rejected(client: AsyncTestClient[Any]) -> None:
    login = await client.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    response = await client.get("/auth/callback", params={"state": state}, follow_redirects=False)
    assert response.status_code == 403


async def test_discord_error_rejected(client: AsyncTestClient[Any]) -> None:
    response = await client.get("/auth/callback", params={"error": "access_denied"}, follow_redirects=False)
    assert response.status_code == 403


async def test_exchange_failure_rejected(client: AsyncTestClient[Any]) -> None:
    fake: FakeOAuthClient = client.app.state.oauth_client
    fake.fail_exchange = True
    login = await client.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    response = await client.get("/auth/callback", params={"code": "c", "state": state}, follow_redirects=False)
    assert response.status_code == 403


async def test_repeat_login_reuses_local_user(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    first_id = (await client.get("/api/session")).json()["user"]["id"]
    await do_login(client)
    assert (await client.get("/api/session")).json()["user"]["id"] == first_id
    assert len(db_rows(client, "SELECT * FROM users")) == 1


async def test_post_login_redirect_is_local(client: AsyncTestClient[Any]) -> None:
    login = await client.get("/auth/login", follow_redirects=False)
    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    callback = await client.get(
        "/auth/callback",
        params={"code": "c", "state": state, "next": "https://evil.example"},
        follow_redirects=False,
    )
    # New accounts are kept on a local, versioned legal-acceptance route;
    # the untrusted `next` parameter is still ignored.
    assert callback.headers["location"] == "/legal/accept"


async def test_oauth_guild_list_cached_at_login(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    rows = db_rows(client, "SELECT * FROM user_guilds")
    assert len(rows) == 1
    assert rows[0]["guild_id"] == "9001"
    assert rows[0]["name"] == "Test Guild"
