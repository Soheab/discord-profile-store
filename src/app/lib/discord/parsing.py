import base64
import re
from contextlib import suppress
from typing import Any, Final
lazy from collections.abc import Mapping

import msgspec

from app.lib.discord.enums import (
    DISPLAY_EFFECT_LABELS,
    DISPLAY_FONT_LABELS,
    TYPING_ANIMATION_LABELS,
    TYPING_SUGGESTION_LABELS,
    CollectibleType,
    label,
)
from app.lib.discord.types import (
    Badge,
    CollectibleOption,
    CollectibleOptions,
    EffectLayer,
    ExtraProfile,
    FrameLayout,
    MemberProfile,
    ProfileEffectOption,
)
lazy from app.lib.discord.models import CurrentUser, GuildMember, TypingIndicatorStyle, UserProfile, UserProfileDetails

_HEX_COLOR = re.compile(r"#?(?:0x)?([0-9a-fA-F]{6}|[0-9a-fA-F]{3})")
_IMAGE_SIGNATURES: Final = (
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
)
_EQUIPPABLE: Final = frozenset(
    {
        CollectibleType.AVATAR_DECORATION,
        CollectibleType.PROFILE_EFFECT,
        CollectibleType.NAMEPLATE,
        CollectibleType.PROFILE_FRAME,
    }
)


def parse_color(value: str) -> int:
    """Turn ``#rrggbb`` (or ``#rgb``, ``0xrrggbb``) into an integer.

    Raises
    ------
    ValueError
        If ``value`` isn't a hex colour.
    """
    match = _HEX_COLOR.fullmatch(value.strip())
    if match is None:
        raise ValueError(f"{value!r} isn't a hex colour like #5865f2.")
    digits = match[1]
    if len(digits) == 3:
        digits = "".join(ch * 2 for ch in digits)
    return int(digits, 16)


def image_data_uri(data: bytes) -> str:
    """Encode an image the way Discord's avatar and banner fields expect.

    Raises
    ------
    ValueError
        If the bytes aren't a PNG, JPEG, GIF or WebP image.
    """
    mime = next((mime for sig, mime in _IMAGE_SIGNATURES if data.startswith(sig)), None)
    if mime is None and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        mime = "image/webp"
    if mime is None:
        raise ValueError("Unsupported image type. Use PNG, JPEG, GIF or WebP.")
    return f"data:{mime};base64,{base64.b64encode(data).decode('ascii')}"


def format_display_style(font_id: int | None, effect_id: int | None, colors: list[int]) -> str:
    """Describe a display name style for the change summary."""
    font = label(DISPLAY_FONT_LABELS, font_id, default="gg Sans")
    effect = label(DISPLAY_EFFECT_LABELS, effect_id, default="Solid")
    hex_colors = ", ".join(f"#{color:06X}" for color in colors)
    return f"{font} · {effect} · {hex_colors}" if hex_colors else f"{font} · {effect}"


def format_theme_colors(colors: list[int] | None) -> str:
    """Describe a two-colour profile theme."""
    if not colors or len(colors) < 2:
        return "Default"
    return f"#{colors[0]:06X} · #{colors[1]:06X}"


def format_typing_style(style: Mapping[str, Any] | None) -> str:
    """Describe a stored typing indicator, like ``🐱🐱🐱 · Wave · "meowing"``."""
    if not style:
        return "Default"
    emojis = "".join(
        e.get("unicode_emoji") or (":custom:" if e.get("custom_emoji_id") else "") for e in style.get("emojis") or []
    )
    animation = label(TYPING_ANIMATION_LABELS, style.get("animation"))
    verb = label(TYPING_SUGGESTION_LABELS, style.get("typing_suggestion"), default="typing")
    return " · ".join(part for part in (emojis, animation, f'"{verb}"') if part)


def typing_style_dict(style: TypingIndicatorStyle | None) -> dict[str, Any] | None:
    """Turn a typing indicator into the JSON stored on snapshots.

    A style that's all defaults is stored as ``None``, the same as never
    having customised it.
    """
    if style is None or style == TypingIndicatorStyle():
        return None
    return msgspec.to_builtins(style)


def extract_badges(profile: UserProfile) -> list[Badge]:
    """Collect the badges that have an icon to show."""
    return [
        Badge(id=badge.id, description=badge.description, icon=badge.icon) for badge in profile.badges if badge.icon
    ]


def _extract_theme_colors(details: UserProfileDetails | None) -> list[int] | None:
    if details is None or not details.theme_colors or len(details.theme_colors) < 2:
        return None
    return [int(details.theme_colors[0]), int(details.theme_colors[1])]


def _extract_frame_sku_id(details: UserProfileDetails | None) -> str | None:
    if details is None:
        return None
    if details.profile_frame is not None:
        sku = details.profile_frame.sku_id or details.profile_frame.id
        if sku:
            return str(sku)
    for item in details.collectibles:
        if item.get("type") == CollectibleType.PROFILE_FRAME:
            sku = item.get("sku_id") or item.get("id")
            if sku:
                return str(sku)
    return None


def extract_extra(user: CurrentUser, profile: UserProfile | None = None) -> ExtraProfile:
    """Collect pronouns, collectibles and display name style.

    Parameters
    ----------
    user : CurrentUser
        The ``/users/@me`` object.
    profile : UserProfile, optional
        The profile response, which is the only place the profile effect,
        profile frame, theme colours, and badges come from.
    """
    nameplate, decoration, styles = user.nameplate, user.decoration, user.styles
    details = profile.user_profile if profile else None
    effect = details.profile_effect if details else None
    return ExtraProfile(
        pronouns=user.pronouns or None,
        nameplate_sku_id=nameplate.sku_id,
        nameplate_asset=nameplate.asset,
        nameplate_label=nameplate.label,
        nameplate_palette=nameplate.palette,
        nameplate_expires_at=nameplate.expires_at,
        avatar_decoration_sku_id=decoration.sku_id,
        avatar_decoration_asset=decoration.asset,
        display_name_font_id=styles.font_id,
        display_name_effect_id=styles.effect_id,
        display_name_colors=list(styles.colors),
        profile_effect_id=effect.id if effect else None,
        profile_frame_sku_id=_extract_frame_sku_id(details),
        theme_colors=_extract_theme_colors(details),
        typing_indicator_style=typing_style_dict(user.typing_indicator_style),
        badges=extract_badges(profile) if profile else [],
    )


def extract_member_profile(member: GuildMember, profile: UserProfile | None = None) -> MemberProfile:
    """Flatten a guild member object into the per-server layout fields."""
    nameplate, decoration, styles = member.nameplate, member.decoration, member.styles
    details = profile.guild_member_profile if profile else None
    effect = details.profile_effect if details else None
    accent = f"#{details.accent_color:06x}" if details and details.accent_color is not None else None
    return MemberProfile(
        nick=member.nick,
        avatar=member.avatar,
        banner=member.banner,
        bio=member.bio or None,
        pronouns=member.pronouns or None,
        nameplate_sku_id=nameplate.sku_id,
        nameplate_asset=nameplate.asset,
        nameplate_label=nameplate.label,
        avatar_decoration_sku_id=decoration.sku_id,
        avatar_decoration_asset=decoration.asset,
        display_name_font_id=styles.font_id,
        display_name_effect_id=styles.effect_id,
        display_name_colors=list(styles.colors),
        accent_color=accent,
        theme_colors=_extract_theme_colors(details),
        profile_effect_id=effect.id if effect else None,
        profile_frame_sku_id=_extract_frame_sku_id(details),
    )


def extract_collectibles(purchases: Any) -> CollectibleOptions:
    """Sort collectibles purchases into decorations, nameplates, effects and frames.

    The purchases payload is loosely shaped (camelCase asset keys, items
    that repeat across bundles), so it's walked as plain JSON.
    """
    decorations: list[CollectibleOption] = []
    nameplates: list[CollectibleOption] = []
    effects: list[ProfileEffectOption] = []
    frames: list[CollectibleOption] = []
    seen: set[tuple[int, str]] = set()
    for purchase in purchases if isinstance(purchases, list) else []:
        if not isinstance(purchase, dict):
            continue
        purchase_name = purchase.get("name") or "Unnamed collectible"
        items = purchase.get("items")
        for item in items if isinstance(items, list) else []:
            # Bundles and unknown kinds added later are skipped, not errors.
            if not isinstance(item, dict) or item.get("type") not in _EQUIPPABLE:
                continue
            kind = item["type"]
            sku_id = str(item.get("sku_id") or purchase.get("sku_id") or "")
            if not sku_id or (kind, sku_id) in seen:
                continue
            seen.add((kind, sku_id))
            if kind == CollectibleType.PROFILE_EFFECT:
                layers = [layer for layer in (item.get("effects") or []) if isinstance(layer, dict)]
                timed = []
                for layer in layers:
                    try:
                        parsed = msgspec.convert(layer, type=EffectLayer)
                    except msgspec.ValidationError:
                        continue
                    if parsed.src and parsed.duration > 0:
                        timed.append(parsed)
                looping = next((layer for layer in layers if layer.get("loop")), layers[0] if layers else {})
                effects.append(
                    ProfileEffectOption(
                        id=str(item.get("id") or sku_id),
                        sku_id=sku_id,
                        name=item.get("title") or purchase_name,
                        description=item.get("description") or purchase.get("summary"),
                        preview_url=item.get("thumbnailPreviewSrc")
                        or item.get("reducedMotionSrc")
                        or item.get("staticFrameSrc"),
                        layers=timed,
                        animation_type=item.get("animationType") if item.get("animationType") in (1, 2) else 0,
                        animated_url=looping.get("src") or item.get("thumbnailPreviewSrc"),
                        static_url=item.get("staticFrameSrc") or item.get("reducedMotionSrc"),
                    )
                )
                continue
            frame = None
            if kind == CollectibleType.PROFILE_FRAME and item.get("layers"):
                with suppress(msgspec.ValidationError):
                    frame = msgspec.convert(item, type=FrameLayout)
            assets = item.get("assets")
            if not isinstance(assets, dict):
                assets = {}
            option = CollectibleOption(
                animated_image_url=assets.get("animated_image_url"),
                static_image_url=assets.get("static_image_url"),
                frame=frame,
                sku_id=sku_id,
                name=item.get("label") or purchase_name if kind == CollectibleType.PROFILE_FRAME else purchase_name,
                asset=item.get("asset"),
                label=item.get("label"),
                palette=item.get("palette"),
            )
            if kind == CollectibleType.AVATAR_DECORATION:
                decorations.append(option)
            elif kind == CollectibleType.NAMEPLATE:
                nameplates.append(option)
            elif kind == CollectibleType.PROFILE_FRAME:
                frames.append(option)

    def by_name[T: (CollectibleOption, ProfileEffectOption)](items: list[T]) -> list[T]:
        return sorted(items, key=lambda item: item.name.casefold())

    return CollectibleOptions(by_name(decorations), by_name(nameplates), by_name(effects), by_name(frames))
