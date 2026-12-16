import msgspec
from msgspec import UNSET, UnsetType

from app.domain.profiles.schemas import Look
from app.domain.profiles.services import live_edit_value
from app.lib.discord import ProfileEdit
from app.lib.discord.enums import PREMIUM_LABELS, label
from app.lib.discord.types import (
    BadgeOption,
    BadgeSettingsInput,
    BadgeState,
    CollectibleOptions,
    CurrentTag,
    ProfileChange,
    RecentAvatar,
)
lazy from app.domain.profiles.schemas import LiveEdit
lazy from app.lib.discord import DiscordAccount


class Capabilities(msgspec.Struct, frozen=True, kw_only=True):
    """What the account's Nitro tier allows."""

    premium: str
    can_set_banner: bool
    can_style_display_name: bool
    can_edit_theme_colors: bool
    can_edit_guild_profiles: bool
    can_edit_badges: bool


class CurrentView(msgspec.Struct, frozen=True, kw_only=True):
    """``GET /api/current``: the live profile."""

    id: str
    look: Look
    tag: CurrentTag | None
    capabilities: Capabilities
    has_pending_snapshot: bool
    """A live edit happened since the last save, so the old profile can still be saved."""
    applied_profile_id: int | None


class ProfileOptions(msgspec.Struct, frozen=True, kw_only=True):
    """``GET /api/current/options``: what the account can pick from."""

    collectibles: CollectibleOptions
    recent_avatars: list[RecentAvatar]


class EditResult(msgspec.Struct, frozen=True, kw_only=True):
    """What a live edit changed, and the snapshot it saved, if asked to."""

    changes: list[ProfileChange]
    snapshot_id: int | None = None


def capabilities(account: DiscordAccount) -> Capabilities:
    """Describe what the account's Nitro tier unlocks."""
    me = account.me
    return Capabilities(
        premium=label(PREMIUM_LABELS, me.premium_type, default="No Nitro"),
        can_set_banner=me.can_set_banner,
        can_style_display_name=me.can_style_display_name,
        can_edit_theme_colors=me.can_edit_theme_colors,
        can_edit_guild_profiles=me.can_edit_guild_profiles,
        can_edit_badges=me.can_edit_badges,
    )


async def current_view(account: DiscordAccount, applied_profile_id: int | None) -> CurrentView:
    """Build the live profile view. Images are Discord CDN URLs, nothing is downloaded."""
    tag = await account.current_tag()
    fields = await account.snapshot(include_media=False, current_tag=tag)
    me = account.me
    look = Look.from_fields(
        fields,
        avatar_url=me.avatar_url,
        banner_url=me.banner_url,
        avatar_decoration_url=me.decoration_url,
    )
    return CurrentView(
        id=me.id,
        look=look,
        tag=tag,
        capabilities=capabilities(account),
        has_pending_snapshot=account.pending_snapshot is not None,
        applied_profile_id=applied_profile_id,
    )


async def badge_state(account: DiscordAccount) -> BadgeState:
    """List owned badges in display order, hidden ones last."""
    owned = await account.owned_badges()
    settings = await account.badge_settings()
    by_id = {badge.badge_id: badge for badge in owned}
    hidden = set(settings.hidden_badges)
    order = [i for i in settings.display_order if i in by_id and i not in hidden]
    order += [b.badge_id for b in owned if b.badge_id not in hidden and b.badge_id not in order]
    order += [b.badge_id for b in owned if b.badge_id in hidden]
    return BadgeState(
        badges=[
            BadgeOption(
                id=i,
                name=by_id[i].name or f"Badge {i}",
                description=by_id[i].description or by_id[i].info_label,
                icon_url=by_id[i].simple_icon_url,
                hidden=i in hidden,
            )
            for i in order
        ],
        settings=BadgeSettingsInput(
            display_order=[i for i in order if i not in hidden],
            hidden_badges=[i for i in order if i in hidden],
        ),
    )


def _text(value: str | UnsetType | None) -> str | None:
    """Missing means "keep" (``None``); clearing means an empty string."""
    if isinstance(value, UnsetType):
        return None
    return value or ""


def _image(value: bytes | UnsetType | None) -> bytes | None:
    return value if isinstance(value, bytes) else None


def to_profile_edit(edit: LiveEdit) -> ProfileEdit:
    """Translate the API's "missing means keep, null means clear" into :class:`ProfileEdit`."""
    style = None if isinstance(edit.display_name, UnsetType) else edit.display_name
    typing = edit.typing_indicator
    return ProfileEdit(
        global_name=_text(edit.global_name),
        bio=_text(edit.bio),
        pronouns=_text(edit.pronouns),
        note=_text(edit.note),
        accent_color=None if isinstance(edit.accent_color, UnsetType) else edit.accent_color,
        avatar=_image(edit.avatar),
        remove_avatar=edit.avatar is None,
        avatar_id=None if isinstance(edit.avatar_id, UnsetType) else edit.avatar_id,
        banner=_image(edit.banner),
        remove_banner=edit.banner is None,
        nameplate_sku_id=live_edit_value(edit.nameplate_sku_id),
        avatar_decoration_sku_id=live_edit_value(edit.avatar_decoration_sku_id),
        profile_effect_id=live_edit_value(edit.profile_effect_id),
        profile_frame_sku_id=live_edit_value(edit.profile_frame_sku_id),
        update_theme_colors=edit.theme_colors is not UNSET,
        theme_colors=None if edit.theme_colors is None or isinstance(edit.theme_colors, UnsetType) else list(edit.theme_colors),
        update_display_name=style is not None,
        display_name_font_id=style.font_id if style else None,
        display_name_effect_id=style.effect_id if style else None,
        display_name_colors=[f"#{color:06x}" for color in style.colors] if style else None,
        update_tag=edit.tag_guild_id is not UNSET,
        tag_guild_id=None if isinstance(edit.tag_guild_id, UnsetType) else edit.tag_guild_id,
        update_typing_indicator=typing is not UNSET,
        typing_indicator_style=None if typing is None or isinstance(typing, UnsetType) else typing.to_stored(),
        badge_settings=None if isinstance(edit.badges, UnsetType) else edit.badges.to_stored(),
    )
