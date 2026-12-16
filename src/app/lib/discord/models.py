from typing import Final

import msgspec

from app.lib.discord.enums import PremiumType
from app.lib.discord.http import CDN_ROOT

# Shapes of the Discord API responses we read. Fields we don't use are left
# out and ignored when decoding; ids stay strings, as Discord sends them.


BANNER_TIERS: Final = frozenset({PremiumType.TIER_1, PremiumType.TIER_2})


class Nameplate(msgspec.Struct, frozen=True):
    """An equipped nameplate collectible."""

    sku_id: str | None = None
    asset: str | None = None
    label: str | None = None
    palette: str | None = None
    expires_at: int | None = None


class Collectibles(msgspec.Struct, frozen=True):
    """Collectibles equipped on a user or guild member."""

    nameplate: Nameplate | None = None


class AvatarDecoration(msgspec.Struct, frozen=True):
    """An equipped avatar decoration."""

    asset: str | None = None
    sku_id: str | None = None


class DisplayNameStyles(msgspec.Struct, frozen=True):
    """The font, effect and colours of a display name."""

    font_id: int | None = None
    effect_id: int | None = None
    colors: list[int] = []


class TypingIndicatorEmoji(msgspec.Struct, frozen=True, omit_defaults=True):
    """One of the three emojis shown instead of the typing dots.

    Exactly one of ``custom_emoji_id`` and ``unicode_emoji`` is set.
    """

    custom_emoji_id: str | None = None
    unicode_emoji: str | None = None
    animated: bool = False


class TypingIndicatorStyle(msgspec.Struct, frozen=True):
    """A custom typing indicator.

    ``animation`` and ``typing_suggestion`` stay plain ints so values newer
    than :mod:`app.lib.discord.enums` survive a round trip.
    """

    emojis: list[TypingIndicatorEmoji] = []
    animation: int = 0
    typing_suggestion: int = 0


class PrimaryGuild(msgspec.Struct, frozen=True):
    """The server tag a user shows next to their name."""

    identity_guild_id: str | None = None
    identity_enabled: bool | None = None
    tag: str | None = None
    badge: str | None = None

    @property
    def badge_url(self) -> str | None:
        """CDN URL of the tag badge."""
        if self.identity_guild_id is None or self.badge is None:
            return None
        return f"{CDN_ROOT}/guild-tag-badges/{self.identity_guild_id}/{self.badge}.png?size=64"


class _Styled(msgspec.Struct, frozen=True):
    """Fields shared by the user and the guild member objects."""

    avatar: str | None = None
    banner: str | None = None
    bio: str | None = None
    pronouns: str | None = None
    avatar_decoration_data: AvatarDecoration | None = None
    collectibles: Collectibles | None = None
    display_name_styles: DisplayNameStyles | None = None

    @property
    def nameplate(self) -> Nameplate:
        """The equipped nameplate, or an empty one."""
        nameplate = self.collectibles.nameplate if self.collectibles else None
        return nameplate or Nameplate()

    @property
    def decoration(self) -> AvatarDecoration:
        """The equipped avatar decoration, or an empty one."""
        return self.avatar_decoration_data or AvatarDecoration()

    @property
    def styles(self) -> DisplayNameStyles:
        """The display name style, or the default one."""
        return self.display_name_styles or DisplayNameStyles()


class CurrentUser(_Styled, frozen=True):
    """``GET /users/@me``."""

    id: str = ""
    username: str = ""
    global_name: str | None = None
    accent_color: int | None = None
    premium_type: int | None = None
    primary_guild: PrimaryGuild | None = None
    typing_indicator_style: TypingIndicatorStyle | None = None

    @property
    def display_name(self) -> str:
        """The global name, falling back to the username."""
        return self.global_name or self.username

    @property
    def accent_hex(self) -> str | None:
        """The accent colour as ``#rrggbb``."""
        return f"#{self.accent_color:06x}" if self.accent_color is not None else None

    @property
    def avatar_url(self) -> str | None:
        """Full size avatar URL (GIF when animated)."""
        if self.avatar is None:
            return None
        ext = "gif" if self.avatar.startswith("a_") else "png"
        return f"{CDN_ROOT}/avatars/{self.id}/{self.avatar}.{ext}?size=1024"

    @property
    def banner_url(self) -> str | None:
        """Banner URL (GIF when animated)."""
        if self.banner is None:
            return None
        ext = "gif" if self.banner.startswith("a_") else "png"
        return f"{CDN_ROOT}/banners/{self.id}/{self.banner}.{ext}?size=512"

    @property
    def decoration_url(self) -> str | None:
        """URL of the equipped avatar decoration's image."""
        if self.decoration.asset is None:
            return None
        return f"{CDN_ROOT}/avatar-decoration-presets/{self.decoration.asset}.png?size=256&passthrough=true"

    @property
    def can_set_banner(self) -> bool:
        """Profile banners need Nitro Classic or Nitro."""
        return self.premium_type in BANNER_TIERS

    @property
    def can_style_display_name(self) -> bool:
        """Display name styles need full Nitro."""
        return self.premium_type == PremiumType.TIER_2

    @property
    def can_edit_theme_colors(self) -> bool:
        """Profile theme colours need full Nitro."""
        return self.premium_type == PremiumType.TIER_2

    @property
    def can_edit_badges(self) -> bool:
        """The client marks badge hiding and order as Nitro-only; which tiers isn't documented."""
        return bool(self.premium_type)

    @property
    def can_edit_guild_profiles(self) -> bool:
        """Per-server profiles need full Nitro, so the feature is gated on it."""
        return self.premium_type == PremiumType.TIER_2


class GuildMember(_Styled, frozen=True):
    """``GET /users/@me/guilds/{guild_id}/member``."""

    nick: str | None = None


class ProfileEffect(msgspec.Struct, frozen=True):
    """An equipped profile effect."""

    id: str | None = None


class ProfileFrame(msgspec.Struct, frozen=True):
    """An equipped profile frame."""

    sku_id: str | None = None
    id: str | None = None


class UserProfileDetails(msgspec.Struct, frozen=True):
    """The ``user_profile`` or ``guild_member_profile`` part of a profile response."""

    accent_color: int | None = None
    profile_effect: ProfileEffect | None = None
    profile_frame: ProfileFrame | None = None
    theme_colors: list[int] | None = None
    collectibles: list[dict[str, object]] = []


class ProfileBadge(msgspec.Struct, frozen=True):
    """An account badge as Discord returns it."""

    id: str = ""
    description: str = ""
    icon: str | None = None


class UserBadge(msgspec.Struct, frozen=True, kw_only=True):
    """An entry of ``GET /users/@me/badges``, which lists unowned badges too."""

    badge_id: int
    name: str = ""
    description: str | None = None
    info_label: str | None = None
    rarity: int | None = None
    simple_icon_url: str | None = None
    complex_icon_static_url: str | None = None
    complex_icon_animated_url: str | None = None
    owned: bool = False
    hidden: bool = False
    current_tier: str | None = None


class UserBadges(msgspec.Struct, frozen=True):
    """``GET /users/@me/badges``."""

    badges: list[UserBadge] = []


class BadgeSettings(msgspec.Struct, frozen=True):
    """``/users/@me/badges/settings``: shown badges in order, and hidden ones."""

    display_order: list[int] = []
    hidden_badges: list[int] = []


class UserProfile(msgspec.Struct, frozen=True):
    """``GET /users/{user_id}/profile``."""

    user_profile: UserProfileDetails | None = None
    guild_member_profile: UserProfileDetails | None = None
    badges: list[ProfileBadge] = []


class PartialGuild(msgspec.Struct, frozen=True):
    """An entry of ``GET /users/@me/guilds``."""

    id: str
    name: str
    icon: str | None = None

    @property
    def icon_url(self) -> str | None:
        """Icon URL (GIF when animated)."""
        if self.icon is None:
            return None
        ext = "gif" if self.icon.startswith("a_") else "png"
        return f"{CDN_ROOT}/icons/{self.id}/{self.icon}.{ext}?size=1024"


class GuildProfile(msgspec.Struct, frozen=True):
    """``GET /guilds/{guild_id}/profile``, where the server tag lives."""

    id: str
    name: str = ""
    tag: str | None = None
    badge_hash: str | None = None

    @property
    def badge_url(self) -> str | None:
        """URL of the tag badge."""
        if self.badge_hash is None:
            return None
        ext = "gif" if self.badge_hash.startswith("a_") else "png"
        return f"{CDN_ROOT}/guild-tag-badges/{self.id}/{self.badge_hash}.{ext}?size=1024"


class RecentAvatarEntry(msgspec.Struct, frozen=True):
    """One entry of ``GET /users/@me/avatars``."""

    id: str = ""
    storage_hash: str = ""
    description: str | None = None


class RecentAvatars(msgspec.Struct, frozen=True):
    """``GET /users/@me/avatars``."""

    avatars: list[RecentAvatarEntry] = []


class Note(msgspec.Struct, frozen=True):
    """``GET /users/@me/notes/{user_id}``."""

    note: str | None = None
