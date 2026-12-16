from typing import Annotated, Any, Literal

import msgspec

from app.lib.discord.enums import MAX_BADGE_IDS, MAX_DISPLAY_NAME_COLORS, TYPING_INDICATOR_EMOJI_COUNT


class Badge(msgspec.Struct, frozen=True):
    """An account badge, shown on snapshots for reference.

    Badges can't be changed, so they're never applied.
    """

    id: str
    description: str
    icon: str


class ExtraProfile(msgspec.Struct, frozen=True, kw_only=True):
    """The parts of a profile that ``ClientUser`` never modelled.

    The current-profile templates read these by name.
    """

    pronouns: str | None = None
    nameplate_sku_id: str | None = None
    nameplate_asset: str | None = None
    nameplate_label: str | None = None
    nameplate_palette: str | None = None
    nameplate_expires_at: int | None = None
    avatar_decoration_sku_id: str | None = None
    avatar_decoration_asset: str | None = None
    display_name_font_id: int | None = None
    display_name_effect_id: int | None = None
    display_name_colors: list[int] = []
    profile_effect_id: str | None = None
    profile_frame_sku_id: str | None = None
    theme_colors: list[int] | None = None
    typing_indicator_style: dict[str, Any] | None = None
    badges: list[Badge] = []


class Guild(msgspec.Struct, frozen=True):
    """A server the user is in, as the pages list it."""

    id: str
    name: str
    icon_url: str | None = None


class TaggedGuild(msgspec.Struct, frozen=True):
    """A server whose tag the user can wear."""

    id: str
    name: str
    tag: str
    icon_url: str | None = None
    badge_url: str | None = None


class CurrentTag(msgspec.Struct, frozen=True):
    """The server tag the user is wearing right now."""

    id: str
    name: str
    tag: str
    badge_url: str | None = None

    @property
    def label(self) -> str:
        """``Server name (TAG)``."""
        return f"{self.name} ({self.tag})"


class FrameLayer(msgspec.Struct, frozen=True):
    """A frame image and its placement around the profile."""

    id: str
    type: Literal["staple", "rail", "border"]
    order: Literal["front", "back"]
    anchor: Literal["top", "bottom", "center"]
    responsive: bool = False


class FrameLayout(msgspec.Struct, frozen=True):
    """Frame dimensions at the original design width."""

    layers: list[FrameLayer]
    inner_width: int
    overflow_top: int = 0
    overflow_bottom: int = 0
    overflow_horizontal: int = 0


class EffectSource(msgspec.Struct, frozen=True):
    """An alternate image for a randomized layer."""

    src: str


class EffectPosition(msgspec.Struct, frozen=True):
    """Layer offset in pixels."""

    x: int = 0
    y: int = 0


class EffectLayer(msgspec.Struct, frozen=True, rename="camel"):
    """A timed part of a collectible profile effect."""

    src: str
    duration: int
    width: int = 0
    height: int = 0
    loop: bool = False
    start: int = 0
    loop_delay: int = 0
    z_index: int = 0
    position: EffectPosition = EffectPosition()
    randomized_sources: list[EffectSource] = []


class CollectibleOption(msgspec.Struct, frozen=True):
    """An avatar decoration, frame or nameplate the user owns."""

    sku_id: str
    name: str
    frame: FrameLayout | None = None
    asset: str | None = None
    label: str | None = None
    palette: str | None = None
    animated_image_url: str | None = None
    static_image_url: str | None = None


class ProfileEffectOption(msgspec.Struct, frozen=True, kw_only=True):
    """A profile effect the user owns."""

    id: str
    sku_id: str
    name: str
    description: str | None = None
    preview_url: str | None = None
    animated_url: str | None = None
    static_url: str | None = None
    animation_type: Literal[0, 1, 2] = 0
    layers: list[EffectLayer] = []


class CollectibleOptions(msgspec.Struct, frozen=True):
    """Everything the user can equip from their collectibles purchases."""

    decorations: list[CollectibleOption] = []
    nameplates: list[CollectibleOption] = []
    profile_effects: list[ProfileEffectOption] = []
    profile_frames: list[CollectibleOption] = []


class RecentAvatar(msgspec.Struct, frozen=True):
    """One of the last few avatars Discord keeps for the user."""

    id: str
    storage_hash: str
    url: str
    description: str | None = None


class MemberProfile(msgspec.Struct, frozen=True, kw_only=True):
    """The user's profile overrides in one server, flattened.

    Field names match the saved per-server layouts.
    """

    nick: str | None = None
    avatar: str | None = None
    banner: str | None = None
    bio: str | None = None
    pronouns: str | None = None
    nameplate_sku_id: str | None = None
    nameplate_asset: str | None = None
    nameplate_label: str | None = None
    avatar_decoration_sku_id: str | None = None
    avatar_decoration_asset: str | None = None
    display_name_font_id: int | None = None
    display_name_effect_id: int | None = None
    display_name_colors: list[int] = []
    accent_color: str | None = None
    theme_colors: list[int] | None = None
    profile_effect_id: str | None = None
    profile_frame_sku_id: str | None = None


class ProfileChange(msgspec.Struct, frozen=True):
    """One line of the "what changed" summary after an edit."""

    field: str
    old: str | None
    new: str | None


type Snowflake = Annotated[str, msgspec.Meta(min_length=1, max_length=20, pattern=r"^\d+$")]


class TypingEmojiInput(msgspec.Struct, frozen=True, forbid_unknown_fields=True, omit_defaults=True):
    """A typing indicator emoji as users and share files send it."""

    custom_emoji_id: Snowflake | None = None
    unicode_emoji: Annotated[str, msgspec.Meta(min_length=1, max_length=32)] | None = None
    animated: bool = False

    def __post_init__(self) -> None:
        if (self.custom_emoji_id is None) == (self.unicode_emoji is None):
            raise ValueError("Each typing indicator emoji needs either a custom emoji id or a unicode emoji.")


class TypingIndicatorInput(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """A typing indicator as users and share files send it.

    Animation and suggestion values aren't limited to the ones we know, so
    a share file made against a newer Discord still imports.
    """

    emojis: Annotated[list[TypingEmojiInput], msgspec.Meta(max_length=TYPING_INDICATOR_EMOJI_COUNT)] = []
    animation: Annotated[int, msgspec.Meta(ge=0, le=0xFFFF)] = 0
    typing_suggestion: Annotated[int, msgspec.Meta(ge=0, le=0xFFFF)] = 0

    def __post_init__(self) -> None:
        if len(self.emojis) not in {0, TYPING_INDICATOR_EMOJI_COUNT}:
            raise ValueError(f"A typing indicator has exactly {TYPING_INDICATOR_EMOJI_COUNT} emojis, or none.")

    def to_stored(self) -> dict[str, Any] | None:
        """Return the JSON kept on snapshots; all defaults means ``None``."""
        if self == TypingIndicatorInput():
            return None
        return msgspec.to_builtins(self)


type DisplayNameColors = Annotated[
    list[Annotated[int, msgspec.Meta(ge=0, le=0xFFFFFF)]], msgspec.Meta(max_length=MAX_DISPLAY_NAME_COLORS)
]

type ThemeColors = Annotated[
    list[Annotated[int, msgspec.Meta(ge=0, le=0xFFFFFF)]], msgspec.Meta(min_length=2, max_length=2)
]


type BadgeIds = Annotated[list[Annotated[int, msgspec.Meta(ge=0, le=0xFFFF)]], msgspec.Meta(max_length=MAX_BADGE_IDS)]


class BadgeSettingsInput(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Which badges show, in order, and which are hidden.

    Ids aren't limited to known badges. Ids the account doesn't own are
    dropped when applying, so a share file from another account still works.
    """

    display_order: BadgeIds = []
    hidden_badges: BadgeIds = []

    def __post_init__(self) -> None:
        shown, hidden = set(self.display_order), set(self.hidden_badges)
        if len(shown) != len(self.display_order) or len(hidden) != len(self.hidden_badges):
            raise ValueError("A badge can only be listed once.")
        if shown & hidden:
            raise ValueError("A badge can't be both shown and hidden.")

    def to_stored(self) -> dict[str, Any]:
        """Return the JSON kept on snapshots."""
        return msgspec.to_builtins(self)


class BadgeOption(msgspec.Struct, frozen=True, kw_only=True):
    """A badge the account owns, for the badge editor."""

    id: int
    name: str
    description: str | None = None
    icon_url: str | None = None
    hidden: bool


class BadgeState(msgspec.Struct, frozen=True, kw_only=True):
    """``GET /api/current/badges``: owned badges in display order, hidden ones last."""

    badges: list[BadgeOption]
    settings: BadgeSettingsInput
