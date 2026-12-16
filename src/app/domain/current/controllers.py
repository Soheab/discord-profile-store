from typing import Any

from litestar import Controller, Request, get, patch, post
from litestar.exceptions import ClientException

from app.domain.auth.guards import require_user
from app.domain.current.services import (
    CurrentView,
    EditResult,
    ProfileOptions,
    badge_state,
    current_view,
    to_profile_edit,
)
from app.domain.profiles.services import GuildProfileService, ProfileService, check_global_limit
from app.lib.rate_limit import check_rate_limit
lazy from app.config import AppConfig
lazy from app.db.models import User
lazy from app.domain.profiles.schemas import LiveEdit
lazy from app.lib.discord import DiscordAccount
lazy from app.lib.discord.types import BadgeState, TaggedGuild


class CurrentProfileController(Controller):
    """The live Discord profile: read it, edit it, refresh it."""

    path = "/api/current"
    guards = (require_user,)

    @get()
    async def current(self, auth_user: User, discord: DiscordAccount, profiles: ProfileService) -> CurrentView:
        """Return the live profile."""
        applied = await profiles.applied_for(auth_user.id)
        return await current_view(discord, applied.id if applied else None)

    @get("/options")
    async def options(self, discord: DiscordAccount) -> ProfileOptions:
        """List the collectibles and recent avatars the account can pick from."""
        return ProfileOptions(collectibles=await discord.collectibles(), recent_avatars=await discord.recent_avatars())

    @get("/tags")
    async def tag_options(self, discord: DiscordAccount, refresh: bool = False) -> list[TaggedGuild]:
        """List servers whose tag the account can wear."""
        return await discord.tagged_guilds(refresh=refresh)

    @get("/badges")
    async def badges(self, discord: DiscordAccount) -> BadgeState:
        """List owned badges in display order, with which are hidden.

        Change them with ``PATCH /api/current`` and a ``badges`` field.
        """
        return await badge_state(discord)

    @post("/refresh", status_code=204)
    async def refresh(self, discord: DiscordAccount) -> None:
        """Reload the profile from Discord, dropping cached options."""
        await discord.refresh()

    @patch()
    async def edit(
        self,
        data: LiveEdit,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User,
        discord: DiscordAccount,
        profiles: ProfileService,
        guild_profiles: GuildProfileService,
    ) -> EditResult:
        """Change the live profile, and optionally save the result as a snapshot.

        The profile from before the edit is kept in memory, so it can still
        be saved afterwards with ``POST /api/profiles``.
        """
        check_rate_limit(request, "profile_apply")
        save_as = data.save_as if isinstance(data.save_as, str) else None
        if save_as is not None:
            await check_global_limit(config.limits, profiles, guild_profiles, auth_user.id)
        before = await discord.snapshot()
        try:
            changes = await discord.edit(to_profile_edit(data))
        except ValueError as exc:
            raise ClientException(detail=str(exc)) from exc
        if save_as is not None:
            snapshot = await profiles.create_for(auth_user.id, save_as, await discord.snapshot())
            await profiles.mark_applied(auth_user.id, snapshot.id)
            discord.pending_snapshot = None
            return EditResult(changes=changes, snapshot_id=snapshot.id)
        if changes:
            discord.pending_snapshot = before
            await profiles.mark_applied(auth_user.id, None)
        return EditResult(changes=changes)
