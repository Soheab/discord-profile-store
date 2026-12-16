from datetime import UTC, datetime
from typing import Any
lazy from collections.abc import AsyncGenerator

import pytest
from advanced_alchemy.base import BigIntAuditBase
from advanced_alchemy.exceptions import NotFoundError
lazy from sqlalchemy.ext.asyncio import AsyncSession

from app.config import SessionConfig
from app.db.models import DiscordCredential, TokenStatus, User
from app.domain.accounts.services import CredentialService
from app.domain.auth.services import SessionService, UserService
from app.domain.profiles.services import TEXT_FIELDS, GuildProfileService, ProfileService
from tests.conftest import schema_db_config, test_schema

LOOK: dict[str, Any] = {"username": "tester", "global_name": "Tester", "badges": []}


@pytest.fixture
async def session() -> AsyncGenerator[AsyncSession]:
    async with test_schema() as schema:
        config = schema_db_config(schema)
        engine = config.get_engine()
        async with engine.begin() as conn:
            await conn.run_sync(BigIntAuditBase.metadata.create_all)
        async with config.get_session() as db_session:
            yield db_session
        await engine.dispose()


async def make_user(session: AsyncSession, discord_id: str) -> User:
    user, _ = await UserService(session=session).record_login(
        discord_id=discord_id, username=f"user{discord_id}", global_name=None, avatar_hash=None
    )
    return user


async def test_global_snapshots_isolated_by_user(session: AsyncSession) -> None:
    profiles = ProfileService(session=session)
    a, b = await make_user(session, "1"), await make_user(session, "2")
    profile = await profiles.create_for(a.id, "look A", LOOK)

    assert [p.id for p in await profiles.list_for(a.id)] == [profile.id]
    assert await profiles.list_for(b.id) == []
    # Guessing the id doesn't help.
    with pytest.raises(NotFoundError):
        await profiles.get_for(b.id, profile.id)
    # Writes are scoped to the owner.
    await profiles.update_for(b.id, profile.id, {"name": "stolen"}, TEXT_FIELDS)
    await profiles.delete_for(b.id, profile.id)
    await session.refresh(profile)
    assert profile.name == "look A"
    assert (await profiles.get_for(a.id, profile.id)).id == profile.id


async def test_guild_snapshots_isolated_by_user(session: AsyncSession) -> None:
    layouts = GuildProfileService(session=session)
    a, b = await make_user(session, "1"), await make_user(session, "2")
    layout = await layouts.create_for(a.id, "9", "layout", {"nick": "hey"})

    assert len(await layouts.list_for(a.id, "9")) == 1
    assert await layouts.list_for(b.id, "9") == []
    with pytest.raises(NotFoundError):
        await layouts.get_for(b.id, layout.id)


async def test_applied_state_scoped_per_user(session: AsyncSession) -> None:
    profiles = ProfileService(session=session)
    a, b = await make_user(session, "1"), await make_user(session, "2")
    first = await profiles.create_for(a.id, "one", LOOK)
    second = await profiles.create_for(a.id, "two", LOOK)
    await profiles.mark_applied(a.id, first.id)
    await profiles.mark_applied(a.id, second.id)
    # Only one snapshot is applied at a time (and the index enforces it).
    applied = await profiles.applied_for(a.id)
    assert applied is not None
    assert applied.id == second.id
    assert await profiles.applied_for(b.id) is None
    # Another user can't mark someone else's snapshot.
    await profiles.mark_applied(b.id, first.id)
    assert await profiles.applied_for(b.id) is None


async def test_user_deletion_cascades(session: AsyncSession) -> None:
    users, sessions = UserService(session=session), SessionService(session=session)
    credentials, profiles = CredentialService(session=session), ProfileService(session=session)
    user = await make_user(session, "1")
    await profiles.create_for(user.id, "look", LOOK)
    await credentials.create(
        DiscordCredential(
            user_id=user.id,
            encrypted_token=b"ct",
            nonce=b"n",
            key_version=1,
            status=TokenStatus.VALID,
            validated_at=datetime.now(UTC),
        )
    )
    await sessions.start(user.id, SessionConfig())
    await session.flush()

    await users.delete(user.id)
    session.expunge_all()
    assert await users.get_one_or_none(id=user.id) is None
    assert await credentials.get_one_or_none(user_id=user.id) is None
    assert await sessions.list_for(user.id) == []
    assert await profiles.list_for(user.id) == []
