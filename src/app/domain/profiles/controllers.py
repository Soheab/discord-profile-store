from typing import Any

from litestar import Controller, Request, Response, delete, get, patch, post
from litestar.exceptions import ClientException

from app.domain.auth.guards import require_user
from app.domain.profiles.schemas import ApplyInput, ApplyResult, FailedField, NameInput, SnapshotEdit, SnapshotView
from app.domain.profiles.services import (
    GuildProfileService,
    ProfileService,
    check_global_limit,
    image_response,
    snapshot_changes,
)
from app.lib.discord.account import ApplyRejectedError
from app.lib.discord.types import CollectibleOptions
from app.lib.rate_limit import check_rate_limit
lazy from app.config import AppConfig
lazy from app.db.models import User
lazy from app.domain.analytics.services import AnalyticsService
lazy from app.lib.discord import DiscordAccount


class ProfilesController(Controller):
    """Saved global snapshots."""

    path = "/api/profiles"
    guards = (require_user,)

    @get()
    async def list_profiles(self, auth_user: User, profiles: ProfileService) -> list[SnapshotView]:
        """List every saved snapshot, newest first."""
        return await profiles.views_for(auth_user.id)

    @post()
    async def create(
        self,
        data: NameInput,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User,
        discord: DiscordAccount,
        profiles: ProfileService,
        guild_profiles: GuildProfileService,
        analytics: AnalyticsService,
    ) -> SnapshotView:
        """Save the live profile as a new snapshot.

        Right after a live edit, the profile from before the edit is saved
        instead, so the edit can still be undone.
        """
        check_rate_limit(request, "profile_write")
        await check_global_limit(config.limits, profiles, guild_profiles, auth_user.id)
        snapshot = discord.pending_snapshot
        if snapshot is None:
            # Never trust what's cached: the snapshot must match Discord.
            await discord.refresh()
            snapshot = await discord.snapshot()
        created = await profiles.create_for(auth_user.id, data.name, snapshot)
        discord.pending_snapshot = None
        await analytics.record(config.analytics, auth_user.id, "snapshot_created", {"snapshot_type": "global"})
        await analytics.record(config.analytics, auth_user.id, "global_snapshot_created")
        return (await profiles.views_for(auth_user.id, created.id))[0]

    @get("/{profile_id:int}")
    async def detail(self, profile_id: int, auth_user: User, profiles: ProfileService) -> SnapshotView:
        """Return one snapshot."""
        return (await profiles.views_for(auth_user.id, profile_id))[0]

    @patch("/{profile_id:int}")
    async def edit(
        self,
        profile_id: int,
        data: SnapshotEdit,
        request: Request[Any, Any, Any],
        auth_user: User,
        account: DiscordAccount | None,
        profiles: ProfileService,
    ) -> SnapshotView:
        """Change a saved snapshot. Nothing is sent to Discord.

        Collectibles can only be swapped for ones the account owns, so
        changing them needs a working token.
        """
        check_rate_limit(request, "profile_write")
        await profiles.get_for(auth_user.id, profile_id)
        options = await account.collectibles() if account else CollectibleOptions()
        try:
            fields = snapshot_changes(
                data,
                options,
                can_set_banner=bool(account and account.me.can_set_banner),
                can_style=bool(account and account.me.can_style_display_name),
            )
        except ValueError as exc:
            raise ClientException(detail=str(exc)) from exc
        await profiles.update_for(auth_user.id, profile_id, fields, ProfileService.EDITABLE)
        return (await profiles.views_for(auth_user.id, profile_id))[0]

    @delete("/{profile_id:int}", status_code=204)
    async def remove(
        self, profile_id: int, request: Request[Any, Any, Any], auth_user: User, profiles: ProfileService
    ) -> None:
        """Delete a snapshot."""
        check_rate_limit(request, "profile_write")
        await profiles.delete_for(auth_user.id, profile_id)

    @post("/{profile_id:int}/apply")
    async def apply(
        self,
        profile_id: int,
        data: ApplyInput,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User,
        discord: DiscordAccount,
        profiles: ProfileService,
        guild_profiles: GuildProfileService,
    ) -> ApplyResult:
        """Make the live profile match a snapshot.

        If the live profile isn't saved anywhere, nothing happens until the
        user either confirms (``force``) or names a snapshot to save it as.
        """
        check_rate_limit(request, "profile_apply")
        profile = await profiles.get_for(auth_user.id, profile_id)
        if data.save_current_as is not None:
            await check_global_limit(config.limits, profiles, guild_profiles, auth_user.id)
            await profiles.create_for(auth_user.id, data.save_current_as, await discord.snapshot())
        elif not data.force and await profiles.applied_for(auth_user.id) is None:
            return ApplyResult(applied=False, needs_confirmation=True)
        try:
            ignored = await discord.apply(profile.to_dict(), exclude=set(data.exclude))
        except ApplyRejectedError as exc:
            return ApplyResult(
                applied=False,
                failed_fields=[
                    FailedField(field=item.field, label=item.label, message=item.message) for item in exc.fields
                ],
            )
        except ValueError as exc:
            raise ClientException(detail=str(exc)) from exc
        await profiles.mark_applied(auth_user.id, profile_id)
        discord.pending_snapshot = None
        return ApplyResult(applied=True, ignored=ignored)

    @get("/{profile_id:int}/images/{field:str}")
    async def image(self, profile_id: int, field: str, auth_user: User, profiles: ProfileService) -> Response[bytes]:
        """Serve a snapshot's ``avatar``, ``banner`` or ``avatar_decoration``."""
        return image_response(await profiles.image_for(auth_user.id, profile_id, field))
