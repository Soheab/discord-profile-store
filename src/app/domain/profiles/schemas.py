from datetime import datetime
from typing import Annotated, Any
lazy from collections.abc import Mapping

import msgspec
from msgspec import UNSET, UnsetType

from app.lib.discord.http import CDN_ROOT
from app.lib.discord.types import (
    Badge,
    BadgeSettingsInput,
    DisplayNameColors,
    Snowflake,
    ThemeColors,
    TypingIndicatorInput,
)
lazy from app.db.models import GuildProfile, Profile

type ShortText = Annotated[str, msgspec.Meta(max_length=32)]
type Pronouns = Annotated[str, msgspec.Meta(max_length=40)]
type Bio = Annotated[str, msgspec.Meta(max_length=4000)]
type Note = Annotated[str, msgspec.Meta(max_length=256)]
type SnapshotName = Annotated[str, msgspec.Meta(min_length=1, max_length=100)]
type HexColor = Annotated[str, msgspec.Meta(pattern=r"^#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")]
type Image = Annotated[bytes, msgspec.Meta(min_length=1, max_length=10 * 1024 * 1024)]
"""Base64 in JSON. Discord's own upload limit is lower than this."""


def decoration_url(asset: str | None) -> str | None:
    """CDN URL of an avatar decoration asset."""
    return f"{CDN_ROOT}/avatar-decoration-presets/{asset}.png?size=160&passthrough=true" if asset else None


class Nameplate(msgspec.Struct, frozen=True, kw_only=True):
    """An equipped nameplate. The browser builds the asset URLs."""

    sku_id: str
    asset: str | None = None
    label: str | None = None
    palette: str | None = None
    expires_at: int | None = None


class DisplayNameStyle(msgspec.Struct, frozen=True, kw_only=True):
    """Font, effect and colours of a display name. Unknown ids pass through."""

    font_id: int | None = None
    effect_id: int | None = None
    colors: list[int] = []


class ServerTag(msgspec.Struct, frozen=True, kw_only=True):
    """A worn server tag."""

    guild_id: str
    text: str | None = None
    badge_url: str | None = None


class Look(msgspec.Struct, frozen=True, kw_only=True):
    """Everything a profile card shows, live or saved. Never any bytes."""

    username: str | None = None
    global_name: str | None = None
    avatar_url: str | None = None
    banner_url: str | None = None
    avatar_decoration_url: str | None = None
    avatar_decoration_sku_id: str | None = None
    accent_color: str | None = None
    bio: str | None = None
    pronouns: str | None = None
    note: str | None = None
    tag: ServerTag | None = None
    nameplate: Nameplate | None = None
    display_name: DisplayNameStyle = msgspec.field(default_factory=DisplayNameStyle)
    profile_effect_id: str | None = None
    profile_frame_sku_id: str | None = None
    theme_colors: list[int] | None = None
    typing_indicator: dict[str, Any] | None = None
    badges: list[Badge] = []
    badge_settings: dict[str, Any] | None = None

    @classmethod
    def from_fields(cls, fields: Mapping[str, Any], **urls: str | None) -> Look:
        """Build from snapshot-shaped fields; image URLs are passed in."""
        nameplate = None
        if sku := fields.get("nameplate_sku_id"):
            nameplate = Nameplate(
                sku_id=sku,
                asset=fields.get("nameplate_asset"),
                label=fields.get("nameplate_label"),
                palette=fields.get("nameplate_palette"),
                expires_at=fields.get("nameplate_expires_at"),
            )
        tag = None
        if guild_id := fields.get("tag_guild_id"):
            tag = ServerTag(guild_id=guild_id, text=fields.get("tag_text"), badge_url=fields.get("tag_badge_url"))
        return cls(
            username=fields.get("username"),
            global_name=fields.get("global_name"),
            avatar_decoration_sku_id=fields.get("avatar_decoration_sku_id"),
            accent_color=fields.get("accent_color"),
            bio=fields.get("bio"),
            pronouns=fields.get("pronouns"),
            note=fields.get("note"),
            tag=tag,
            nameplate=nameplate,
            display_name=DisplayNameStyle(
                font_id=fields.get("display_name_font_id"),
                effect_id=fields.get("display_name_effect_id"),
                colors=list(fields.get("display_name_colors") or []),
            ),
            profile_effect_id=fields.get("profile_effect_id"),
            profile_frame_sku_id=fields.get("profile_frame_sku_id"),
            theme_colors=list(fields["theme_colors"]) if fields.get("theme_colors") else None,
            typing_indicator=fields.get("typing_indicator_style"),
            badges=[msgspec.convert(b, Badge) for b in fields.get("badges") or []],
            badge_settings=fields.get("badge_settings"),
            avatar_decoration_url=urls.get("avatar_decoration_url")
            or decoration_url(fields.get("avatar_decoration_asset")),
            avatar_url=urls.get("avatar_url"),
            banner_url=urls.get("banner_url"),
        )


class ImageFlags(msgspec.Struct, frozen=True):
    """Which image columns of a row are set, read without loading them."""

    avatar: bool = False
    banner: bool = False
    avatar_decoration: bool = False


def _image_url(base: str, field: str, version: datetime) -> str:
    # The timestamp makes the URL change whenever the image might have.
    return f"{base}/images/{field}?v={int(version.timestamp())}"


class SnapshotView(msgspec.Struct, frozen=True, kw_only=True):
    """A saved global snapshot."""

    id: int
    name: str
    is_applied: bool
    created_at: datetime
    updated_at: datetime
    look: Look

    @classmethod
    def build(cls, profile: Profile, images: ImageFlags) -> SnapshotView:
        """Build from a row whose images may not be loaded."""
        base = f"/api/profiles/{profile.id}"
        fields = {column: getattr(profile, column) for column in _SNAPSHOT_COLUMNS}
        urls = {
            f"{field}_url": _image_url(base, field, profile.updated_at)
            for field in ("avatar", "banner", "avatar_decoration")
            if getattr(images, field)
        }
        return cls(
            id=profile.id,
            name=profile.name,
            is_applied=profile.is_applied,
            created_at=profile.created_at,
            updated_at=profile.updated_at,
            look=Look.from_fields(fields, **urls),
        )


class LayoutView(msgspec.Struct, frozen=True, kw_only=True):
    """A saved per-server layout."""

    id: int
    guild_id: str
    name: str
    nick: str | None
    is_applied: bool
    created_at: datetime
    look: Look

    @classmethod
    def build(cls, layout: GuildProfile, images: ImageFlags) -> LayoutView:
        """Build from a row whose images may not be loaded."""
        base = f"/api/servers/{layout.guild_id}/layouts/{layout.id}"
        fields = {column: getattr(layout, column) for column in _LAYOUT_COLUMNS}
        urls = {
            f"{field}_url": _image_url(base, field, layout.updated_at)
            for field in ("avatar", "banner")
            if getattr(images, field)
        }
        return cls(
            id=layout.id,
            guild_id=layout.guild_id,
            name=layout.name,
            nick=layout.nick,
            is_applied=layout.is_applied,
            created_at=layout.created_at,
            look=Look.from_fields(fields, **urls),
        )


_LOOK_FIELDS = (
    "bio",
    "pronouns",
    "accent_color",
    "nameplate_sku_id",
    "nameplate_asset",
    "nameplate_label",
    "avatar_decoration_sku_id",
    "avatar_decoration_asset",
    "display_name_font_id",
    "display_name_effect_id",
    "display_name_colors",
    "theme_colors",
    "profile_effect_id",
    "profile_frame_sku_id",
)
_SNAPSHOT_COLUMNS = (
    *_LOOK_FIELDS,
    "username",
    "global_name",
    "note",
    "tag_guild_id",
    "tag_text",
    "tag_badge_url",
    "nameplate_palette",
    "nameplate_expires_at",
    "typing_indicator_style",
    "badges",
    "badge_settings",
)
_LAYOUT_COLUMNS = _LOOK_FIELDS


class StyleInput(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """A display name style. Ids aren't limited to known ones."""

    font_id: Annotated[int, msgspec.Meta(ge=1, le=0xFFFF)] | None = None
    effect_id: Annotated[int, msgspec.Meta(ge=1, le=0xFFFF)] | None = None
    colors: DisplayNameColors = []


class LiveEdit(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``PATCH /api/current``. Leave a field out to keep it; ``null`` clears it."""

    global_name: ShortText | UnsetType | None = UNSET
    bio: Bio | UnsetType | None = UNSET
    pronouns: Pronouns | UnsetType | None = UNSET
    accent_color: HexColor | UnsetType = UNSET
    note: Note | UnsetType | None = UNSET
    avatar: Image | UnsetType | None = UNSET
    avatar_id: Snowflake | UnsetType = UNSET
    """One of the recent avatars, instead of an upload."""
    banner: Image | UnsetType | None = UNSET
    nameplate_sku_id: Snowflake | UnsetType | None = UNSET
    avatar_decoration_sku_id: Snowflake | UnsetType | None = UNSET
    profile_effect_id: Snowflake | UnsetType | None = UNSET
    profile_frame_sku_id: Snowflake | UnsetType | None = UNSET
    theme_colors: ThemeColors | UnsetType | None = UNSET
    display_name: StyleInput | UnsetType = UNSET
    tag_guild_id: Snowflake | UnsetType | None = UNSET
    typing_indicator: TypingIndicatorInput | UnsetType | None = UNSET
    badges: BadgeSettingsInput | UnsetType = UNSET
    """Badge order and hidden badges; ids the account doesn't own are dropped."""
    save_as: SnapshotName | UnsetType = UNSET
    """Also save the result as a new snapshot with this name."""


class SnapshotEdit(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``PATCH /api/profiles/{id}``. Nothing is sent to Discord."""

    name: SnapshotName | UnsetType = UNSET
    username: Annotated[str, msgspec.Meta(min_length=1, max_length=32)] | UnsetType = UNSET
    global_name: ShortText | UnsetType | None = UNSET
    bio: Bio | UnsetType | None = UNSET
    pronouns: Pronouns | UnsetType | None = UNSET
    accent_color: HexColor | UnsetType | None = UNSET
    note: Note | UnsetType | None = UNSET
    avatar: Image | UnsetType | None = UNSET
    banner: Image | UnsetType | None = UNSET
    nameplate_sku_id: Snowflake | UnsetType | None = UNSET
    avatar_decoration_sku_id: Snowflake | UnsetType | None = UNSET
    profile_effect_id: Snowflake | UnsetType | None = UNSET
    profile_frame_sku_id: Snowflake | UnsetType | None = UNSET
    theme_colors: ThemeColors | UnsetType | None = UNSET
    display_name: StyleInput | UnsetType = UNSET
    typing_indicator: TypingIndicatorInput | UnsetType | None = UNSET
    badges: BadgeSettingsInput | UnsetType | None = UNSET
    """``null`` stops the snapshot from changing badges when applied."""


class MemberEdit(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``PATCH /api/servers/{guild_id}``: the live profile in one server."""

    nick: ShortText | UnsetType | None = UNSET
    bio: Bio | UnsetType | None = UNSET
    pronouns: Pronouns | UnsetType | None = UNSET
    accent_color: HexColor | UnsetType | None = UNSET
    avatar: Image | UnsetType | None = UNSET
    banner: Image | UnsetType | None = UNSET
    nameplate_sku_id: Snowflake | UnsetType | None = UNSET
    avatar_decoration_sku_id: Snowflake | UnsetType | None = UNSET
    profile_effect_id: Snowflake | UnsetType | None = UNSET
    profile_frame_sku_id: Snowflake | UnsetType | None = UNSET
    theme_colors: ThemeColors | UnsetType | None = UNSET
    display_name: StyleInput | UnsetType = UNSET


class LayoutInput(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``POST /api/servers/{guild_id}/layouts``: save live server profile plus optional unsaved edits."""

    name: SnapshotName
    nick: ShortText | UnsetType | None = UNSET
    bio: Bio | UnsetType | None = UNSET
    pronouns: Pronouns | UnsetType | None = UNSET
    accent_color: HexColor | UnsetType | None = UNSET
    avatar: Image | UnsetType | None = UNSET
    banner: Image | UnsetType | None = UNSET
    nameplate_sku_id: Snowflake | UnsetType | None = UNSET
    avatar_decoration_sku_id: Snowflake | UnsetType | None = UNSET
    profile_effect_id: Snowflake | UnsetType | None = UNSET
    profile_frame_sku_id: Snowflake | UnsetType | None = UNSET
    theme_colors: ThemeColors | UnsetType | None = UNSET
    display_name: StyleInput | UnsetType = UNSET


class NameInput(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """A body with just a name, for saving snapshots and layouts."""

    name: SnapshotName


class ApplyInput(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``POST /api/profiles/{id}/apply``.

    Applying over a live profile that isn't saved anywhere asks first:
    pass ``force`` to go ahead anyway, or ``save_current_as`` to snapshot it.
    Pass ``exclude`` to skip specific fields Discord rejected (e.g. a rate-limited banner).
    """

    force: bool = False
    save_current_as: SnapshotName | None = None
    exclude: list[str] = []


class LayoutApplyInput(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """``POST /api/servers/{guild_id}/layouts/{id}/apply`` and ``apply-profile``."""

    exclude: list[str] = []


class FailedField(msgspec.Struct, frozen=True, kw_only=True):
    """One field Discord rejected during apply, which the user can choose to exclude."""

    field: str
    label: str
    message: str


class ApplyResult(msgspec.Struct, frozen=True, kw_only=True):
    """What happened when applying."""

    applied: bool
    needs_confirmation: bool = False
    ignored: list[str] = []
    """Fields Discord accepted but didn't change, so the user knows."""
    failed_fields: list[FailedField] = []
    """Fields Discord rejected, so the UI can offer to apply without them."""
