from __future__ import annotations

from typing import Any

lazy from litestar.testing import AsyncTestClient

from tests.conftest import do_login

# All SPA pages use the same shell and load their navigation in the browser.
HEADER_PAGES = (
    "/",
    "/current",
    "/profiles",
    "/servers",
    "/about",
    "/account",
    "/console",
    "/terms",
    "/privacy",
)


async def test_pages_serve_the_same_shell(client: AsyncTestClient[Any]) -> None:
    await do_login(client)
    shell = (await client.get("/")).content
    for path in HEADER_PAGES:
        response = await client.get(path)
        assert response.status_code == 200, path
        assert response.content == shell, path
