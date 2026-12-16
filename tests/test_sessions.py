from __future__ import annotations

import hashlib
from typing import Any

lazy from litestar.testing import AsyncTestClient

from tests.conftest import csrf_headers, db_exec, db_rows, do_login

COOKIE = "session-dev"


async def _session_rows(client: AsyncTestClient[Any]) -> list[dict[str, Any]]:
    return db_rows(client, "SELECT * FROM user_sessions")


async def test_only_hash_is_persisted(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    raw = client.cookies[COOKIE]
    rows = await _session_rows(client)
    assert len(rows) == 1
    stored = rows[0]["token_hash"]
    assert stored != raw
    assert stored == hashlib.sha256(raw.encode()).hexdigest()
    # Raw token never stored anywhere in the row.
    assert raw not in str(rows[0])


async def test_cookie_attributes(client: AsyncTestClient[Any]) -> None:
    fake = client.app.state.oauth_client
    login = await client.get("/auth/login", follow_redirects=False)
    from urllib.parse import parse_qs, urlparse

    state = parse_qs(urlparse(login.headers["location"]).query)["state"][0]
    callback = await client.get("/auth/callback", params={"code": "c", "state": state}, follow_redirects=False)
    set_cookie = callback.headers["set-cookie"].lower()
    assert "httponly" in set_cookie
    assert "samesite=lax" in set_cookie
    assert "path=/" in set_cookie
    assert "domain" not in set_cookie
    assert fake is not None


async def test_missing_cookie_401(client: AsyncTestClient[Any]) -> None:
    assert (await client.get("/api/session")).json()["user"] is None
    assert (await client.get("/api/account")).status_code == 401
    assert (await client.get("/api/profiles")).status_code == 401


async def test_garbage_cookie_401(client: AsyncTestClient[Any]) -> None:
    client.cookies.set(COOKIE, "not-a-real-token")
    assert (await client.get("/api/session")).json()["user"] is None


async def test_logout_revokes_session(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    response = await client.post("/auth/logout", headers=csrf_headers(), follow_redirects=False)
    assert response.status_code < 400
    assert (await client.get("/api/session")).json()["user"] is None


async def test_logout_all_revokes_everything(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    await do_login(client)  # second session
    await client.post("/auth/logout-all", headers=csrf_headers(), follow_redirects=False)
    assert await _session_rows(client) == []
    assert (await client.get("/api/session")).json()["user"] is None


async def test_expired_session_401(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    db_exec(client, "UPDATE user_sessions SET expires_at = '2000-01-01T00:00:00+00:00'")
    assert (await client.get("/api/session")).json()["user"] is None


async def test_sessions_listing_hides_hashes(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    listing = (await client.get("/api/account")).json()["sessions"]
    assert len(listing) == 1
    assert listing[0]["current"] is True
    assert "token_hash" not in listing[0]


async def test_account_deletion(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    response = await client.delete("/api/account", headers=csrf_headers())
    assert response.status_code == 200
    assert (await client.get("/api/session")).json()["user"] is None
    assert db_rows(client, "SELECT * FROM users") == []
    assert db_rows(client, "SELECT * FROM user_sessions") == []


async def test_session_isolation_between_users(client: AsyncTestClient[Any]) -> None:
    await do_login(client, discord_user_id=111)
    first_me = (await client.get("/api/session")).json()["user"]
    await do_login(client, discord_user_id=222, username="other")
    second_me = (await client.get("/api/session")).json()["user"]
    assert first_me["id"] != second_me["id"]
    assert second_me["discord_id"] == "222"
