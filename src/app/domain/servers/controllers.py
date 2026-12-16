from typing import Any

import msgspec
from litestar import Controller, Request, Response, delete, get, patch, post
from litestar.exceptions import ClientException, PermissionDeniedException

from app.domain.auth.guards import require_user
from app.domain.profiles.schemas import (
    ApplyResult,
    FailedField,
    LayoutApplyInput,
    LayoutInput,
    LayoutView,
    Look,
    MemberEdit,
)
from app.domain.profiles.services import (
    GuildProfileService,
    ProfileService,
    check_guild_limit,
    image_response,
    member_changes,
)
from app.lib.discord.account import ApplyRejectedError
from app.lib.discord.http import CDN_ROOT
from app.lib.discord.types import Guild, MemberProfile
from app.lib.guilds import list_guilds
from app.lib.rate_limit import check_rate_limit
lazy from app.config import AppConfig
lazy from app.db.models import User
lazy from app.domain.servers.services import UserGuildService
lazy from app.lib.discord import DiscordAccount

# Global snapshot fields that have a per-server equivalent. Note, server tag,
# typing indicator, and badges are global-only.
_GLOBAL_TO_GUILD = (
    "avatar",
    "banner",
    "bio",
    "pronouns",
    "accent_color",
    "nameplate_sku_id",
    "avatar_decoration_sku_id",
    "display_name_font_id",
    "display_name_effect_id",
    "display_name_colors",
    "theme_colors",
    "profile_effect_id",
    "profile_frame_sku_id",
)


class ServerSummary(msgspec.Struct, frozen=True, kw_only=True):
    """A server in the list."""

    id: str
    name: str
    icon_url: str | None
    layout_count: int


class ServerDetail(msgspec.Struct, frozen=True, kw_only=True):
    """``GET /api/servers/{guild_id}``."""

    guild: Guild
    nick: str | None
    look: Look
    layouts: list[LayoutView]


def _nitro(account: DiscordAccount) -> DiscordAccount:
    """Per-server profiles need full Nitro."""
    if not account.me.can_edit_guild_profiles:
        raise PermissionDeniedException(detail="Per-server profiles need Discord Nitro.")
    return account


def _member_look(account: DiscordAccount, guild_id: str, member: MemberProfile) -> Look:
    base = f"{CDN_ROOT}/guilds/{guild_id}/users/{account.me.id}"

    def url(kind: str, image_hash: str | None, size: int) -> str | None:
        if image_hash is None:
            return None
        ext = "gif" if image_hash.startswith("a_") else "png"
        return f"{base}/{kind}/{image_hash}.{ext}?size={size}"

    return Look.from_fields(
        msgspec.structs.asdict(member),
        avatar_url=url("avatars", member.avatar, 256),
        banner_url=url("banners", member.banner, 600),
    )


class ServersController(Controller):
    """Per-server profiles: browse servers, edit live, save and apply layouts."""

    path = "/api/servers"
    guards = (require_user,)

    @get()
    async def list_servers(
        self,
        auth_user: User,
        discord: DiscordAccount,
        guild_profiles: GuildProfileService,
        user_guilds: UserGuildService,
    ) -> list[ServerSummary]:
        """List the user's servers with how many layouts each has."""
        account = _nitro(discord)
        counts = await guild_profiles.counts_by_guild(auth_user.id)
        return [
            ServerSummary(id=g.id, name=g.name, icon_url=g.icon_url, layout_count=counts.get(g.id, 0))
            for g in await list_guilds(user_guilds, auth_user.id, account)
        ]

    @get("/{guild_id:int}")
    async def detail(
        self,
        guild_id: int,
        auth_user: User,
        discord: DiscordAccount,
        guild_profiles: GuildProfileService,
        user_guilds: UserGuildService,
        refresh: bool = False,
    ) -> ServerDetail:
        """Return one server's live profile and its saved layouts."""
        account, guild = _nitro(discord), str(guild_id)
        known = next((g for g in await list_guilds(user_guilds, auth_user.id, account) if g.id == guild), None)
        member = await account.member_profile(guild, refresh=refresh)
        return ServerDetail(
            guild=known or Guild(id=guild, name=guild),
            nick=member.nick,
            look=_member_look(account, guild, member),
            layouts=await guild_profiles.views_for(auth_user.id, guild),
        )

    @patch("/{guild_id:int}", status_code=204)
    async def edit(
        self, guild_id: int, data: MemberEdit, request: Request[Any, Any, Any], discord: DiscordAccount
    ) -> None:
        """Change the live profile in one server, straight on Discord."""
        check_rate_limit(request, "profile_apply")
        account = _nitro(discord)
        try:
            changes = member_changes(data, await account.collectibles())
        except ValueError as exc:
            raise ClientException(detail=str(exc)) from exc
        await account.edit_member_profile(str(guild_id), changes)

    @post("/{guild_id:int}/layouts")
    async def save_layout(
        self,
        guild_id: int,
        data: LayoutInput,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User,
        discord: DiscordAccount,
        profiles: ProfileService,
        guild_profiles: GuildProfileService,
    ) -> list[LayoutView]:
        """Save the live profile in a server (optionally with unsaved edits) as a layout."""
        check_rate_limit(request, "profile_write")
        account, guild = _nitro(discord), str(guild_id)
        await check_guild_limit(config.limits, profiles, guild_profiles, auth_user.id, guild)
        snapshot = await account.member_snapshot(guild)
        try:
            overrides = member_changes(data, await account.collectibles())
        except ValueError as exc:
            raise ClientException(detail=str(exc)) from exc
        await guild_profiles.create_for(auth_user.id, guild, data.name, snapshot | overrides)
        return await guild_profiles.views_for(auth_user.id, guild)

    @post("/{guild_id:int}/layouts/{layout_id:int}/apply", status_code=200)
    async def apply_layout(
        self,
        guild_id: int,
        layout_id: int,
        request: Request[Any, Any, Any],
        auth_user: User,
        discord: DiscordAccount,
        guild_profiles: GuildProfileService,
        data: LayoutApplyInput | None = None,
    ) -> ApplyResult:
        """Apply a saved layout to the server it belongs to."""
        check_rate_limit(request, "profile_apply")
        account = _nitro(discord)
        layout = await guild_profiles.get_for(auth_user.id, layout_id)
        if layout.guild_id != str(guild_id):
            raise ClientException(detail="That layout belongs to another server.")
        exclude = set(data.exclude) if data is not None else set()
        try:
            await account.apply_member_profile(layout.guild_id, layout.to_dict(), exclude=exclude)
        except ApplyRejectedError as exc:
            return ApplyResult(
                applied=False,
                failed_fields=[
                    FailedField(field=item.field, label=item.label, message=item.message) for item in exc.fields
                ],
            )
        await guild_profiles.mark_applied(auth_user.id, layout.guild_id, layout_id)
        return ApplyResult(applied=True)

    @delete("/{guild_id:int}/layouts/{layout_id:int}", status_code=204)
    async def delete_layout(
        self,
        guild_id: int,
        layout_id: int,
        request: Request[Any, Any, Any],
        auth_user: User,
        guild_profiles: GuildProfileService,
    ) -> None:
        """Delete a saved layout."""
        check_rate_limit(request, "profile_write")
        await guild_profiles.delete_for(auth_user.id, layout_id)

    @get("/{guild_id:int}/layouts/{layout_id:int}/images/{field:str}")
    async def layout_image(
        self, layout_id: int, field: str, auth_user: User, guild_profiles: GuildProfileService
    ) -> Response[bytes]:
        """Serve a layout's ``avatar`` or ``banner``."""
        return image_response(await guild_profiles.image_for(auth_user.id, layout_id, field))

    @post("/{guild_id:int}/apply-profile/{profile_id:int}", status_code=200)
    async def apply_profile(
        self,
        guild_id: int,
        profile_id: int,
        request: Request[Any, Any, Any],
        auth_user: User,
        discord: DiscordAccount,
        profiles: ProfileService,
        data: LayoutApplyInput | None = None,
    ) -> ApplyResult:
        """Apply a global snapshot to one server, using the fields servers support."""
        check_rate_limit(request, "profile_apply")
        account = _nitro(discord)
        profile = await profiles.get_for(auth_user.id, profile_id)
        layout = {field: getattr(profile, field) for field in _GLOBAL_TO_GUILD}
        layout["nick"] = profile.global_name or profile.username
        exclude = set(data.exclude) if data is not None else set()
        try:
            await account.apply_member_profile(str(guild_id), layout, exclude=exclude)
        except ApplyRejectedError as exc:
            return ApplyResult(
                applied=False,
                failed_fields=[
                    FailedField(field=item.field, label=item.label, message=item.message) for item in exc.fields
                ],
            )
        return ApplyResult(applied=True)
