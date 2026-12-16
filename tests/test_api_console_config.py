from __future__ import annotations

from tests.conftest import csrf_headers, do_login, make_config, running_app


async def test_api_console_can_be_disabled() -> None:
    async with running_app(make_config(enable_api_console=False)) as client:
        await do_login(client)
        session = (await client.get("/api/session")).json()
        assert session["features"]["api_console"] is False
        response = await client.post("/api/console", json={"endpoint": "/users/@me"}, headers=csrf_headers())
        assert response.status_code == 404
