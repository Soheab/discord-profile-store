from typing import Any, ClassVar
lazy from collections.abc import Mapping

from advanced_alchemy.exceptions import NotFoundError
from advanced_alchemy.repository import SQLAlchemyAsyncRepository
from advanced_alchemy.service import SQLAlchemyAsyncRepositoryService
from litestar.response import Response
from msgspec import UNSET
from sqlalchemy import func, select, update
from sqlalchemy.orm import defer
lazy from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import GuildProfile, Profile
from app.domain.profiles.exceptions import ProfileLimitError
from app.domain.profiles.schemas import ImageFlags, LayoutView, SnapshotView
from app.lib.discord.account import REMOVE
from app.lib.discord.parsing import parse_color
lazy from app.config import LimitsConfig
lazy from app.domain.profiles.schemas import LayoutInput, MemberEdit, SnapshotEdit, StyleInput
lazy from app.lib.discord.types import CollectibleOptions

# Text fields a saved snapshot can be edited in place. "name" is the
# snapshot's own label, not a Discord field.
TEXT_FIELDS = frozenset({"name", "global_name", "username", "bio", "pronouns", "accent_color", "note"})
# Style and collectible references (never binary media).
STYLE_FIELDS = frozenset(
    {
        "tag_guild_id",
        "tag_text",
        "tag_badge_url",
        "nameplate_sku_id",
        "nameplate_asset",
        "nameplate_label",
        "nameplate_palette",
        "nameplate_expires_at",
        "avatar_decoration_sku_id",
        "avatar_decoration_asset",
        "display_name_font_id",
        "display_name_effect_id",
        "display_name_colors",
        "theme_colors",
        "profile_effect_id",
        "profile_frame_sku_id",
        "typing_indicator_style",
        "badge_settings",
    }
)
# Binary media, updated separately so a text or style edit can never null it.
MEDIA_FIELDS = frozenset({"avatar", "avatar_decoration", "banner"})
GUILD_FIELDS = frozenset(
    {
        "name",
        "nick",
        "avatar",
        "banner",
        "bio",
        "pronouns",
        "nameplate_sku_id",
        "nameplate_asset",
        "nameplate_label",
        "avatar_decoration_sku_id",
        "avatar_decoration_asset",
        "display_name_font_id",
        "display_name_effect_id",
        "display_name_colors",
        "accent_color",
        "theme_colors",
        "profile_effect_id",
        "profile_frame_sku_id",
    }
)

IMAGE_FIELDS = frozenset({"avatar", "avatar_decoration", "banner"})

# Columns a new snapshot may be built from. Ownership, ids, timestamps and the
# applied flag are always set by the service, never taken from input.
_LOOK_COLUMNS = frozenset(Profile.__table__.columns.keys()) - {
    "id",
    "user_id",
    "name",
    "is_applied",
    "created_at",
    "updated_at",
}


class ProfileService(SQLAlchemyAsyncRepositoryService[Profile]):
    """Global profile snapshots, always scoped to their owner."""

    class Repo(SQLAlchemyAsyncRepository[Profile]):
        model_type = Profile

    repository_type = Repo

    EDITABLE: ClassVar = TEXT_FIELDS | STYLE_FIELDS | MEDIA_FIELDS
    """Columns ``PATCH /api/profiles/{id}`` may write."""

    async def list_for(self, user_id: int) -> list[Profile]:
        """Return a user's snapshots, newest first.

        Parameters
        ----------
        user_id : int
            The owning local user.

        Returns
        -------
        list[Profile]
            The snapshots, including their images.
        """
        return list(await self.list(Profile.user_id == user_id, order_by=Profile.created_at.desc()))

    async def views_for(self, user_id: int, profile_id: int | None = None) -> list[SnapshotView]:
        """Return the user's snapshots (or one of them) without loading any image.

        Raises
        ------
        NotFoundError
            If ``profile_id`` is given and the user has no such snapshot.
        """
        query = (
            select(
                Profile,
                Profile.avatar.is_not(None),
                Profile.banner.is_not(None),
                Profile.avatar_decoration.is_not(None),
            )
            .options(defer(Profile.avatar), defer(Profile.banner), defer(Profile.avatar_decoration))
            .where(Profile.user_id == user_id)
            .order_by(Profile.created_at.desc())
        )
        if profile_id is not None:
            query = query.where(Profile.id == profile_id)
        rows = (await self.repository.session.execute(query)).tuples().all()
        if profile_id is not None and not rows:
            raise NotFoundError
        return [SnapshotView.build(row, ImageFlags(*flags)) for row, *flags in rows]

    async def get_for(self, user_id: int, profile_id: int) -> Profile:
        """Return one snapshot, but only if the user owns it.

        Raises
        ------
        NotFoundError
            If there is no such snapshot for this user. Litestar turns this
            into a 404, so guessing ids from another account leaks nothing.
        """
        return await self.get_one(id=profile_id, user_id=user_id)

    async def count_for(self, user_id: int) -> int:
        """Return how many global snapshots the user has."""
        return await self.count(user_id=user_id)

    async def create_for(self, user_id: int, name: str, look: Mapping[str, Any]) -> Profile:
        """Save a new snapshot from a profile dict.

        Parameters
        ----------
        user_id : int
            The owning local user.
        name : str
            The label the user gave the snapshot.
        look : Mapping[str, Any]
            Profile fields as produced by ``DiscordService.profile_as_dict``
            or a share bundle. Unknown keys are ignored.
        """
        fields = {key: value for key, value in look.items() if key in _LOOK_COLUMNS}
        fields["badges"] = fields.get("badges") or []
        return await self.create(Profile(**fields, user_id=user_id, name=name))

    async def update_for(
        self,
        user_id: int,
        profile_id: int,
        fields: Mapping[str, Any],
        allowed: frozenset[str],
    ) -> None:
        """Update whitelisted columns on one of the user's snapshots.

        Parameters
        ----------
        user_id : int
            The owning local user.
        profile_id : int
            The snapshot to change.
        fields : Mapping[str, Any]
            Column values to write. Keys outside ``allowed`` are dropped.
        allowed : frozenset[str]
            One of ``TEXT_FIELDS``, ``STYLE_FIELDS`` or ``MEDIA_FIELDS``.
        """
        values = {key: value for key, value in fields.items() if key in allowed}
        if values:
            await self.repository.session.execute(
                update(Profile).where(Profile.id == profile_id, Profile.user_id == user_id).values(**values)
            )

    async def delete_for(self, user_id: int, profile_id: int) -> None:
        """Delete one of the user's snapshots; other users' ids are ignored."""
        await self.delete_where(id=profile_id, user_id=user_id)

    async def applied_for(self, user_id: int) -> Profile | None:
        """Return the snapshot currently applied on Discord, if any."""
        return await self.get_one_or_none(user_id=user_id, is_applied=True)

    async def mark_applied(self, user_id: int, profile_id: int | None) -> None:
        """Record which snapshot is applied; ``None`` clears it."""
        session = self.repository.session
        await session.execute(
            update(Profile).where(Profile.user_id == user_id, Profile.is_applied).values(is_applied=False)
        )
        if profile_id is not None:
            await session.execute(
                update(Profile).where(Profile.id == profile_id, Profile.user_id == user_id).values(is_applied=True)
            )

    async def image_for(self, user_id: int, profile_id: int, field: str) -> bytes | None:
        """Load a single image column without the rest of the row."""
        return await _load_image(self.repository.session, Profile, user_id, profile_id, field)


class GuildProfileService(SQLAlchemyAsyncRepositoryService[GuildProfile]):
    """Per-server saved layouts, always scoped to their owner."""

    class Repo(SQLAlchemyAsyncRepository[GuildProfile]):
        model_type = GuildProfile

    repository_type = Repo

    async def list_for(self, user_id: int, guild_id: str | None = None) -> list[GuildProfile]:
        """Return a user's layouts, newest first, optionally for one guild."""
        filters = [GuildProfile.user_id == user_id]
        if guild_id is not None:
            filters.append(GuildProfile.guild_id == guild_id)
        return list(await self.list(*filters, order_by=GuildProfile.created_at.desc()))

    async def views_for(self, user_id: int, guild_id: str) -> list[LayoutView]:
        """Return the user's layouts for one server without loading any image."""
        query = (
            select(GuildProfile, GuildProfile.avatar.is_not(None), GuildProfile.banner.is_not(None))
            .options(defer(GuildProfile.avatar), defer(GuildProfile.banner))
            .where(GuildProfile.user_id == user_id, GuildProfile.guild_id == guild_id)
            .order_by(GuildProfile.created_at.desc())
        )
        rows = (await self.repository.session.execute(query)).tuples().all()
        return [LayoutView.build(row, ImageFlags(*flags)) for row, *flags in rows]

    async def get_for(self, user_id: int, layout_id: int) -> GuildProfile:
        """Return one layout if the user owns it.

        Raises
        ------
        NotFoundError
            If there is no such layout for this user.
        """
        return await self.get_one(id=layout_id, user_id=user_id)

    async def count_for(self, user_id: int, guild_id: str | None = None) -> int:
        """Return how many layouts the user has, optionally for one guild."""
        if guild_id is None:
            return await self.count(user_id=user_id)
        return await self.count(user_id=user_id, guild_id=guild_id)

    async def counts_by_guild(self, user_id: int) -> dict[str, int]:
        """Return the number of saved layouts per guild, in one query."""
        result = await self.repository.session.execute(
            select(GuildProfile.guild_id, func.count())
            .where(GuildProfile.user_id == user_id)
            .group_by(GuildProfile.guild_id)
        )
        return dict(result.tuples().all())

    async def create_for(self, user_id: int, guild_id: str, name: str, look: Mapping[str, Any]) -> GuildProfile:
        """Save a layout from a guild member profile dict."""
        fields = {key: value for key, value in look.items() if key in GUILD_FIELDS}
        fields["name"] = name
        return await self.create(GuildProfile(**fields, user_id=user_id, guild_id=guild_id))

    async def delete_for(self, user_id: int, layout_id: int) -> None:
        """Delete one of the user's layouts; other users' ids are ignored."""
        await self.delete_where(id=layout_id, user_id=user_id)

    async def applied_for(self, user_id: int, guild_id: str) -> GuildProfile | None:
        """Return the layout currently applied in a guild, if any."""
        return await self.get_one_or_none(user_id=user_id, guild_id=guild_id, is_applied=True)

    async def mark_applied(self, user_id: int, guild_id: str, layout_id: int | None) -> None:
        """Record which layout is applied in a guild; ``None`` clears it."""
        session = self.repository.session
        await session.execute(
            update(GuildProfile)
            .where(
                GuildProfile.user_id == user_id,
                GuildProfile.guild_id == guild_id,
                GuildProfile.is_applied,
            )
            .values(is_applied=False)
        )
        if layout_id is not None:
            await session.execute(
                update(GuildProfile)
                .where(
                    GuildProfile.id == layout_id,
                    GuildProfile.user_id == user_id,
                    GuildProfile.guild_id == guild_id,
                )
                .values(is_applied=True)
            )

    async def image_for(self, user_id: int, layout_id: int, field: str) -> bytes | None:
        """Load a single image column without the rest of the row."""
        return await _load_image(self.repository.session, GuildProfile, user_id, layout_id, field)


async def _load_image(
    session: AsyncSession,
    model: type[Profile] | type[GuildProfile],
    user_id: int,
    row_id: int,
    field: str,
) -> bytes | None:
    if field not in IMAGE_FIELDS:
        raise NotFoundError
    column = model.__table__.columns[field]
    found = await session.execute(select(column).where(model.id == row_id, model.user_id == user_id))
    row = found.one_or_none()
    if row is None:
        raise NotFoundError
    return row[0]


def image_response(data: bytes | None) -> Response[bytes]:
    """Serve stored image bytes, or an empty 404 when there are none.

    Image URLs carry a version, so browsers may keep them for a long time;
    they're private because they belong to one account.
    """
    if data is None:
        return Response(b"", status_code=404, media_type="image/png")
    return Response(
        data,
        media_type=_sniff_image_type(data),
        headers={"Cache-Control": "private, max-age=31536000, immutable"},
    )


def _sniff_image_type(data: bytes) -> str:
    if data.startswith(b"GIF8"):
        return "image/gif"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return "image/png"


def _style_fields(style: StyleInput, prefix: str = "display_name") -> dict[str, Any]:
    colors = [] if (style.font_id is None and style.effect_id is None) else list(style.colors)
    return {
        f"{prefix}_font_id": style.font_id,
        f"{prefix}_effect_id": style.effect_id,
        f"{prefix}_colors": colors,
    }


def _collectible_fields(field: str, sku: str | None, options: CollectibleOptions) -> dict[str, Any]:
    """Map a chosen nameplate or decoration to its columns.

    Only owned collectibles can be picked, so the stored asset and label
    always match a real item.

    Raises
    ------
    ValueError
        If the SKU isn't one the account owns.
    """
    kind = "nameplate" if field == "nameplate_sku_id" else "avatar_decoration"
    if sku is None:
        cleared = dict.fromkeys((f"{kind}_sku_id", f"{kind}_asset"))
        if kind == "nameplate":
            cleared |= dict.fromkeys(("nameplate_label", "nameplate_palette", "nameplate_expires_at"))
        return cleared
    owned = options.nameplates if kind == "nameplate" else options.decorations
    chosen = next((item for item in owned if item.sku_id == sku), None)
    if chosen is None:
        raise ValueError(f"That {kind.replace('_', ' ')} isn't one of yours.")
    fields: dict[str, Any] = {f"{kind}_sku_id": chosen.sku_id, f"{kind}_asset": chosen.asset}
    if kind == "nameplate":
        fields |= {"nameplate_label": chosen.label, "nameplate_palette": chosen.palette, "nameplate_expires_at": None}
    return fields


def snapshot_changes(
    edit: SnapshotEdit, options: CollectibleOptions, *, can_set_banner: bool, can_style: bool
) -> dict[str, Any]:
    """Turn a snapshot edit into column values.

    Raises
    ------
    ValueError
        For a collectible the account doesn't own, a banner or styled name
        without the Nitro tier for it, or a bad colour.
    """
    fields: dict[str, Any] = {}
    for name in ("name", "username", "global_name", "bio", "pronouns", "note", "avatar"):
        if (value := getattr(edit, name)) is not UNSET:
            fields[name] = value
    if edit.accent_color is not UNSET:
        fields["accent_color"] = f"#{parse_color(edit.accent_color):06x}" if edit.accent_color else None
    if edit.banner is not UNSET:
        if edit.banner is not None and not can_set_banner:
            raise ValueError("Profile banners need Discord Nitro.")
        fields["banner"] = edit.banner
    for field in ("nameplate_sku_id", "avatar_decoration_sku_id"):
        if (sku := getattr(edit, field)) is not UNSET:
            fields |= _collectible_fields(field, sku, options)
            if field == "avatar_decoration_sku_id":
                # The stored image was of the old decoration.
                fields["avatar_decoration"] = None
    if edit.profile_effect_id is not UNSET:
        if edit.profile_effect_id is not None and all(e.id != edit.profile_effect_id for e in options.profile_effects):
            raise ValueError("That profile effect isn't one of yours.")
        fields["profile_effect_id"] = edit.profile_effect_id
    if edit.profile_frame_sku_id is not UNSET:
        if edit.profile_frame_sku_id is not None and all(
            f.sku_id != edit.profile_frame_sku_id for f in options.profile_frames
        ):
            raise ValueError("That profile frame isn't one of yours.")
        fields["profile_frame_sku_id"] = edit.profile_frame_sku_id
    if edit.theme_colors is not UNSET:
        if edit.theme_colors is not None and not can_style:
            raise ValueError("Profile theme colours need Discord Nitro.")
        fields["theme_colors"] = list(edit.theme_colors) if edit.theme_colors is not None else None
    if edit.display_name is not UNSET:
        if not can_style:
            raise ValueError("Display name styles need Discord Nitro.")
        fields |= _style_fields(edit.display_name)
    if edit.typing_indicator is not UNSET:
        fields["typing_indicator_style"] = edit.typing_indicator.to_stored() if edit.typing_indicator else None
    if edit.badges is not UNSET:
        fields["badge_settings"] = edit.badges.to_stored() if edit.badges else None
    return fields


def member_changes(edit: MemberEdit | LayoutInput, options: CollectibleOptions) -> dict[str, Any]:
    """Turn a live per-server edit into the fields ``edit_member_profile`` takes.

    Raises
    ------
    ValueError
        For a collectible the account doesn't own.
    """
    changes: dict[str, Any] = {}
    for name in ("nick", "bio", "pronouns", "avatar", "banner"):
        if (value := getattr(edit, name)) is not UNSET:
            changes[name] = value
    if edit.accent_color is not UNSET:
        changes["accent_color"] = f"#{parse_color(edit.accent_color):06x}" if edit.accent_color else None
    for field in ("nameplate_sku_id", "avatar_decoration_sku_id"):
        if (sku := getattr(edit, field)) is not UNSET:
            changes |= _collectible_fields(field, sku, options)
    if edit.profile_effect_id is not UNSET:
        if edit.profile_effect_id is not None and all(e.id != edit.profile_effect_id for e in options.profile_effects):
            raise ValueError("That profile effect isn't one of yours.")
        changes["profile_effect_id"] = edit.profile_effect_id
    if edit.profile_frame_sku_id is not UNSET:
        if edit.profile_frame_sku_id is not None and all(
            f.sku_id != edit.profile_frame_sku_id for f in options.profile_frames
        ):
            raise ValueError("That profile frame isn't one of yours.")
        changes["profile_frame_sku_id"] = edit.profile_frame_sku_id
    if edit.theme_colors is not UNSET:
        changes["theme_colors"] = list(edit.theme_colors) if edit.theme_colors is not None else None
    if edit.display_name is not UNSET:
        changes |= _style_fields(edit.display_name)
    return changes


def live_edit_value(value: object, *, remove: bool = True) -> Any:
    """Map ``UNSET``/``None`` to what :class:`ProfileEdit` expects for collectibles."""
    if value is UNSET:
        return None
    if value is None and remove:
        return REMOVE
    return value


async def check_global_limit(
    limits: LimitsConfig,
    profiles: ProfileService,
    guild_profiles: GuildProfileService,
    user_id: int,
) -> None:
    """Refuse a new global snapshot past the configured caps.

    Raises
    ------
    ProfileLimitError
        With a message that can be shown to the user as-is.
    """
    if limits.max_global_profiles > 0 and await profiles.count_for(user_id) >= limits.max_global_profiles:
        raise ProfileLimitError(
            f"You've reached the limit of {limits.max_global_profiles} saved "
            "global profiles. Delete one before saving another."
        )
    await _check_total_limit(limits, profiles, guild_profiles, user_id)


async def check_guild_limit(
    limits: LimitsConfig,
    profiles: ProfileService,
    guild_profiles: GuildProfileService,
    user_id: int,
    guild_id: str,
) -> None:
    """Refuse a new server layout past the configured caps.

    Raises
    ------
    ProfileLimitError
        With a message that can be shown to the user as-is.
    """
    cap = limits.max_guild_profiles_per_guild
    if cap > 0 and await guild_profiles.count_for(user_id, guild_id) >= cap:
        raise ProfileLimitError(
            f"You've reached the limit of {cap} saved layouts for this server. Delete one before saving another."
        )
    await _check_total_limit(limits, profiles, guild_profiles, user_id)


async def _check_total_limit(
    limits: LimitsConfig,
    profiles: ProfileService,
    guild_profiles: GuildProfileService,
    user_id: int,
) -> None:
    if limits.max_total_profiles <= 0:
        return
    total = await profiles.count_for(user_id) + await guild_profiles.count_for(user_id)
    if total >= limits.max_total_profiles:
        raise ProfileLimitError(
            f"You've reached the limit of {limits.max_total_profiles} saved "
            "profiles in total (global + per-server). Delete one before saving another."
        )
