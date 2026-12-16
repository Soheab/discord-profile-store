from enum import IntEnum, StrEnum
from typing import Final

# Values as documented by https://docs.discord.food. Discord adds to these
# without notice, so wire models keep plain ints and strings: a value we
# don't know yet still decodes, round-trips into snapshots and gets sent back
# unchanged. These enums are for labels and for validating what users pick.


class PremiumType(IntEnum):
    """The Nitro subscription on an account. ``NONE`` is deprecated (``null`` instead)."""

    NONE = 0
    TIER_1 = 1
    TIER_2 = 2
    TIER_3 = 3


PREMIUM_LABELS: Final = {
    PremiumType.NONE: "No Nitro",
    PremiumType.TIER_1: "Nitro Classic",
    PremiumType.TIER_2: "Nitro",
    PremiumType.TIER_3: "Nitro Basic",
}


class DisplayNameFont(IntEnum):
    """Fonts for a styled display name."""

    BANGERS = 1
    BIO_RHYME = 2
    CHERRY_BOMB = 3
    CHICLE = 4
    COMPAGNON = 5
    MUSEO_MODERNO = 6
    NEO_CASTEL = 7
    PIXELIFY = 8
    RIBES = 9
    SINISTRE = 10
    DEFAULT = 11
    ZILLA_SLAB = 12
    PLAYPEN_SANS = 13
    ORBITRON = 14
    NEW_ROCKER = 15
    KALAM = 16
    HEXAGON = 17


DISPLAY_FONT_LABELS: Final = {
    DisplayNameFont.BANGERS: "Bangers",
    DisplayNameFont.BIO_RHYME: "BioRhyme",
    DisplayNameFont.CHERRY_BOMB: "Sakura",
    DisplayNameFont.CHICLE: "Jellybean",
    DisplayNameFont.COMPAGNON: "Compagnon",
    DisplayNameFont.MUSEO_MODERNO: "Modern",
    DisplayNameFont.NEO_CASTEL: "Medieval",
    DisplayNameFont.PIXELIFY: "8Bit",
    DisplayNameFont.RIBES: "Ribes",
    DisplayNameFont.SINISTRE: "Vampyre",
    DisplayNameFont.DEFAULT: "gg Sans",
    DisplayNameFont.ZILLA_SLAB: "Tempo",
    DisplayNameFont.PLAYPEN_SANS: "Monkey Bars",
    DisplayNameFont.ORBITRON: "Mainframe",
    DisplayNameFont.NEW_ROCKER: "Headbang",
    DisplayNameFont.KALAM: "Journal",
    DisplayNameFont.HEXAGON: "Vice City",
}

DEPRECATED_FONTS: Final = frozenset(
    {
        DisplayNameFont.BANGERS,
        DisplayNameFont.BIO_RHYME,
        DisplayNameFont.COMPAGNON,
        DisplayNameFont.RIBES,
    }
)
"""Still shown on old snapshots, but no longer offered in pickers."""


class DisplayNameEffect(IntEnum):
    """Effects for a styled display name. 1001-1004 are Discord's test values."""

    SOLID = 1
    GRADIENT = 2
    NEON = 3
    TOON = 4
    POP = 5
    GLOW = 6
    PRISM = 7
    GUMMY = 8
    TEST_1 = 1001
    TEST_2 = 1002
    TEST_3 = 1003
    TEST_4 = 1004


DISPLAY_EFFECT_LABELS: Final = {
    DisplayNameEffect.SOLID: "Solid",
    DisplayNameEffect.GRADIENT: "Gradient",
    DisplayNameEffect.NEON: "Neon",
    DisplayNameEffect.TOON: "Toon",
    DisplayNameEffect.POP: "Pop",
    DisplayNameEffect.GLOW: "Glow",
    DisplayNameEffect.PRISM: "Prism",
    DisplayNameEffect.GUMMY: "Gummy",
}
"""Effects users can pick; the test values are left out."""

MAX_DISPLAY_NAME_COLORS: Final = 5
EFFECT_MAX_COLORS: Final = {
    DisplayNameEffect.GRADIENT: 5,
    DisplayNameEffect.GLOW: 5,
    DisplayNameEffect.PRISM: 5,
    DisplayNameEffect.GUMMY: 5,
}
"""How many colours an effect uses; anything not listed uses one."""


def effect_max_colors(effect_id: int | None) -> int:
    """Return how many colours a display name effect takes.

    Unknown effects get the most, so nothing a newer client set is dropped.
    """
    if effect_id is None:
        return 1
    if effect_id not in DisplayNameEffect:
        return MAX_DISPLAY_NAME_COLORS
    return EFFECT_MAX_COLORS.get(DisplayNameEffect(effect_id), 1)


class TypingIndicatorAnimation(IntEnum):
    """How the typing dots (or emojis) move."""

    DEFAULT = 0
    PULSE = 1
    RING = 2
    WAVE = 3


TYPING_ANIMATION_LABELS: Final = {
    TypingIndicatorAnimation.DEFAULT: "Default",
    TypingIndicatorAnimation.PULSE: "Pulse",
    TypingIndicatorAnimation.RING: "Ring",
    TypingIndicatorAnimation.WAVE: "Wave",
}


class TypingSuggestion(IntEnum):
    """The verb in "{name} is typing..."."""

    DEFAULT = 0
    YAPPING = 1
    VENTING = 2
    OVERSHARING = 3
    BARKING = 4
    BABBLING = 5
    DAYDREAMING = 6
    MEOWING = 7
    PURRING = 8
    CHIRPING = 9
    KEYSMASHING = 10
    THINKING = 11
    SQUEAKING = 12


TYPING_SUGGESTION_LABELS: Final = {
    TypingSuggestion.DEFAULT: "typing",
    TypingSuggestion.YAPPING: "yapping",
    TypingSuggestion.VENTING: "venting",
    TypingSuggestion.OVERSHARING: "oversharing",
    TypingSuggestion.BARKING: "barking",
    TypingSuggestion.BABBLING: "babbling",
    TypingSuggestion.DAYDREAMING: "daydreaming",
    TypingSuggestion.MEOWING: "meowing",
    TypingSuggestion.PURRING: "purring",
    TypingSuggestion.CHIRPING: "chirping",
    TypingSuggestion.KEYSMASHING: "keysmashing",
    TypingSuggestion.THINKING: "thinking",
    TypingSuggestion.SQUEAKING: "squeaking",
}

TYPING_INDICATOR_EMOJI_COUNT: Final = 3
"""A typing indicator has exactly this many emojis, or none."""


class CollectibleType(IntEnum):
    """Kinds of items in a collectibles purchase."""

    AVATAR_DECORATION = 0
    PROFILE_EFFECT = 1
    NAMEPLATE = 2
    PROFILE_FRAME = 3
    BUNDLE = 1000
    VARIANTS_GROUP = 2000
    EXTERNAL_SKU = 3000


class NameplatePalette(StrEnum):
    """Background colours a nameplate can use."""

    NONE = "none"
    CRIMSON = "crimson"
    BERRY = "berry"
    SKY = "sky"
    TEAL = "teal"
    FOREST = "forest"
    BUBBLE_GUM = "bubble_gum"
    VIOLET = "violet"
    COBALT = "cobalt"
    CLOVER = "clover"
    LEMON = "lemon"
    WHITE = "white"


class BadgeId(IntEnum):
    """Ids of ``GET /users/@me/badges``, as seen in the web client (December 2026).

    Discord adds badges often; an unknown id is kept as a plain int.
    """

    NITRO = 1
    PARTNER = 2
    MODERATOR_ALUMNI = 3
    HYPESQUAD_EVENTS = 4
    HYPESQUAD_BRAVERY = 5
    HYPESQUAD_BRILLIANCE = 6
    HYPESQUAD_BALANCE = 7
    BUG_HUNTER = 8
    GOLDEN_BUG_HUNTER = 9
    EARLY_VERIFIED_BOT_DEVELOPER = 10
    EARLY_SUPPORTER = 11
    SERVER_BOOSTING = 12
    LEGACY_USERNAME = 13
    QUESTS = 14
    LAST_MEADOW = 15
    ORBS_APPRENTICE = 16
    GIFTING = 17
    ACCOUNT_AGE = 18
    STREAMING = 19
    GAME_TIME = 20
    GAME_VARIETY = 21
    STAFF = 22
    THE_VOID = 23


MAX_BADGE_IDS: Final = 256
"""Sanity bound on badge id lists; Discord has a few dozen badges."""


def label[E: IntEnum](labels: dict[E, str], value: int | None, *, default: str = "Default") -> str:
    """Name a documented value, or say plainly that it's one we don't know.

    Parameters
    ----------
    labels : dict
        One of the ``*_LABELS`` tables.
    value : int or None
        The raw value from Discord or a snapshot.
    default : str
        What ``None`` means for this field.
    """
    if value is None:
        return default
    for member, text in labels.items():
        if member.value == value:
            return text
    return f"Unknown ({value})"
