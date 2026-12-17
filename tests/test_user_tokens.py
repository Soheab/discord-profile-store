import logging
from datetime import datetime
from typing import Any

import pytest
from litestar import Litestar
from litestar.testing import AsyncTestClient

from app.db.models import TokenStatus
from app.domain.accounts.crypto import CredentialCrypto, CredentialDecryptionError
from app.lib.discord import DiscordAccount, DiscordHTTP
from app.lib.discord.models import CurrentUser
from tests.conftest import TEST_KEY, csrf_headers, db_rows, do_login
lazy from app.config import DiscordConfig

FAKE_TOKEN = "x" * 70

type Client = AsyncTestClient[Litestar]


def fake_login_as(discord_id: str) -> Any:
    """Make ``DiscordAccount.login`` accept FAKE_TOKEN as the given account, offline."""

    async def login(
        cls: type[DiscordAccount], http: DiscordHTTP, token: str, config: DiscordConfig, *, prefetch: bool = True
    ) -> DiscordAccount:
        assert token == FAKE_TOKEN
        return cls(http, token, CurrentUser(id=discord_id, username="tester"), config)

    return classmethod(login)


@pytest.fixture
def mock_discord_login(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(DiscordAccount, "login", fake_login_as("111"))


def credential_rows(client: Client) -> list[dict[str, Any]]:
    return db_rows(client, "SELECT * FROM discord_credentials")


async def put_token(client: Client) -> Any:
    return await client.put("/api/user-token", json={"token": FAKE_TOKEN, "accept_risk": True}, headers=csrf_headers())


async def test_store_token_encrypted_at_rest(client: Client, mock_discord_login: None) -> None:
    await do_login(client)
    response = await put_token(client)
    assert response.status_code == 200
    assert response.json()["configured"] is True
    assert FAKE_TOKEN not in response.text

    rows = credential_rows(client)
    assert len(rows) == 1
    assert FAKE_TOKEN not in str(rows[0])
    assert rows[0]["status"] == TokenStatus.VALID.name
    crypto = CredentialCrypto(TEST_KEY, 1)
    assert crypto.decrypt(rows[0]["encrypted_token"], rows[0]["nonce"], rows[0]["key_version"], rows[0]["user_id"]) == FAKE_TOKEN


async def test_token_must_be_removed_before_a_new_one_is_stored(client: Client, mock_discord_login: None) -> None:
    await do_login(client)
    await put_token(client)
    response = await put_token(client)
    assert response.status_code == 400
    assert "Remove the stored Discord token" in response.json()["detail"]
    assert len(credential_rows(client)) == 1
    assert (await client.get("/api/account")).json()["token"]["configured"] is True


async def test_token_must_match_oauth_account(client: Client, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(DiscordAccount, "login", fake_login_as("999"))
    await do_login(client)  # Discord id 111
    response = await put_token(client)
    assert response.status_code == 400
    assert "different Discord account" in response.json()["detail"]
    assert credential_rows(client) == []


async def test_invalid_token_format_rejected(client: Client) -> None:
    await do_login(client)
    response = await client.put("/api/user-token", json={"token": "short", "accept_risk": True}, headers=csrf_headers())
    assert response.status_code == 400
    assert "short" not in response.json()["detail"]


async def test_status_endpoint_safe_metadata_only(client: Client, mock_discord_login: None) -> None:
    await do_login(client)
    empty = (await client.get("/api/account")).json()["token"]
    assert empty == {"configured": False, "validation_status": None, "updated_at": None}
    await put_token(client)
    status = (await client.get("/api/account")).json()["token"]
    assert set(status) == {"configured", "validation_status", "updated_at"}
    assert status["validation_status"] == "valid"
    assert datetime.fromisoformat(status["updated_at"]).tzinfo is not None
    assert FAKE_TOKEN not in str(status)


async def test_each_user_own_token_and_deletion_isolated(
    client: Client, mock_discord_login: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    await do_login(client, discord_user_id=111)
    await put_token(client)
    monkeypatch.setattr(DiscordAccount, "login", fake_login_as("222"))
    await do_login(client, discord_user_id=222, username="other")
    await put_token(client)
    assert len(credential_rows(client)) == 2

    # Deleting user 222's token leaves user 111's alone.
    await client.delete("/api/user-token", headers=csrf_headers())
    assert len(credential_rows(client)) == 1


async def test_crypto_fails_closed() -> None:
    crypto = CredentialCrypto(TEST_KEY, 1)
    encrypted = crypto.encrypt("secret-token", 1)
    assert crypto.decrypt(encrypted.ciphertext, encrypted.nonce, encrypted.key_version, 1) == "secret-token"
    with pytest.raises(CredentialDecryptionError):
        CredentialCrypto(bytes(32), 1).decrypt(encrypted.ciphertext, encrypted.nonce, encrypted.key_version, 1)
    tampered = bytes([encrypted.ciphertext[0] ^ 1]) + encrypted.ciphertext[1:]
    with pytest.raises(CredentialDecryptionError):
        crypto.decrypt(tampered, encrypted.nonce, encrypted.key_version, 1)
    with pytest.raises(CredentialDecryptionError):
        crypto.decrypt(encrypted.ciphertext, encrypted.nonce, 2, 1)
    # Copied onto another user's row, it must not decrypt.
    with pytest.raises(CredentialDecryptionError):
        crypto.decrypt(encrypted.ciphertext, encrypted.nonce, encrypted.key_version, 2)


async def test_unique_nonces() -> None:
    crypto = CredentialCrypto(TEST_KEY, 1)
    assert len({crypto.encrypt("t", 1).nonce for _ in range(50)}) == 50


async def test_feature_flag_disables_token_operations(disabled_tokens_client: Client) -> None:
    client = disabled_tokens_client
    await do_login(client)
    # Sign-in keeps working.
    assert (await client.get("/api/session")).json()["user"] is not None
    response = await put_token(client)
    assert response.status_code == 400
    assert "disabled" in response.json()["detail"]
    # Snapshot pages still render.
    assert (await client.get("/api/profiles")).status_code == 200


async def test_token_never_logged(client: Client, mock_discord_login: None, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        await do_login(client)
        await put_token(client)
    assert FAKE_TOKEN not in caplog.text


async def test_account_is_remembered_after_storing_token(client: Client, mock_discord_login: None) -> None:
    await do_login(client)
    await put_token(client)
    # The header shows Discord as connected without logging in again.
    accounts = client.app.state.discord_accounts
    assert accounts.get(1) is not None
