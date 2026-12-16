from __future__ import annotations

from typing import Any

lazy from litestar.testing import AsyncTestClient

from tests.conftest import do_login


async def test_live_endpoints_report_when_a_token_is_missing(client: AsyncTestClient[Any]) -> None:
    await do_login(client)

    for path in ("/api/current", "/api/servers"):
        response = await client.get(path)
        assert response.status_code == 409
        assert "Store a working Discord token" in response.json()["detail"]

    session = (await client.get("/api/session")).json()
    assert session["discord_connected"] is False
    assert session["token_status"] is None
