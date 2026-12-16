from typing import Annotated, Any, Final, Literal

import msgspec

from app.lib.discord.types import BadgeSettingsInput, DisplayNameColors, ThemeColors, TypingIndicatorInput
lazy from app.db.models import Profile

BUNDLE_KIND: Final = "discord-profile-store-share"
BUNDLE_VERSION: Final = 1

# Column sizes, so a crafted file can't get past the database's limits.
type Snowflake = Annotated[str, msgspec.Meta(max_length=20, pattern=r"^\d*$")]
type Name = Annotated[str, msgspec.Meta(max_length=32)]
type Color = Annotated[str, msgspec.Meta(max_length=7)]
type LongText = Annotated[str, msgspec.Meta(max_length=4000)]


class ShareGroup(msgspec.Struct, frozen=True, kw_only=True):
    """One checkbox on the share page.

    ``fields`` are copied as they are; ``images`` go in base64-encoded.
    """

    key: str
    label: str
    fields: tuple[str, ...] = ()
    images: tuple[str, ...] = ()
    default: bool = True


# The note is deliberately never offered: it's private to its author and
# must not leave the app through a share file.
SHARE_GROUPS: Final = (
    ShareGroup(key="identity", label="Display name & username", fields=("username", "global_name")),
    ShareGroup(key="avatar", label="Avatar", images=("avatar",)),
    ShareGroup(key="banner", label="Banner", images=("banner",)),
    ShareGroup(key="bio", label="Bio", fields=("bio",)),
    ShareGroup(key="pronouns", label="Pronouns", fields=("pronouns",)),
    ShareGroup(key="accent_color", label="Accent / theme colours", fields=("accent_color", "theme_colors")),
    ShareGroup(
        key="display_name_style",
        label="Display name style (font, effect, colors)",
        fields=("display_name_font_id", "display_name_effect_id", "display_name_colors"),
    ),
    ShareGroup(
        key="avatar_decoration",
        label="Avatar decoration",
        fields=("avatar_decoration_sku_id", "avatar_decoration_asset"),
        images=("avatar_decoration",),
    ),
    ShareGroup(
        key="nameplate",
        label="Nameplate",
        fields=("nameplate_sku_id", "nameplate_asset", "nameplate_label", "nameplate_palette", "nameplate_expires_at"),
    ),
    ShareGroup(key="profile_effect", label="Profile effect", fields=("profile_effect_id",)),
    ShareGroup(key="profile_frame", label="Profile frame", fields=("profile_frame_sku_id",)),
    ShareGroup(key="typing_indicator", label="Typing indicator", fields=("typing_indicator_style",)),
    ShareGroup(key="badges", label="Badge order and hidden badges", fields=("badge_settings",), default=False),
    ShareGroup(
        key="server_tag", label="Server tag", fields=("tag_guild_id", "tag_text", "tag_badge_url"), default=False
    ),
)


class SharedProfile(msgspec.Struct, kw_only=True):
    """The profile inside a share file. Missing fields are simply empty."""

    username: Name = "shared-profile"
    global_name: Name | None = None
    avatar: bytes | None = None
    avatar_decoration: bytes | None = None
    banner: bytes | None = None
    accent_color: Color | None = None
    bio: LongText | None = None
    tag_guild_id: Snowflake | None = None
    tag_text: Annotated[str, msgspec.Meta(max_length=8)] | None = None
    tag_badge_url: LongText | None = None
    pronouns: Annotated[str, msgspec.Meta(max_length=40)] | None = None
    nameplate_sku_id: Snowflake | None = None
    nameplate_asset: LongText | None = None
    nameplate_label: LongText | None = None
    nameplate_palette: Annotated[str, msgspec.Meta(max_length=32)] | None = None
    nameplate_expires_at: int | None = None
    avatar_decoration_sku_id: Snowflake | None = None
    avatar_decoration_asset: LongText | None = None
    display_name_font_id: int | None = None
    display_name_effect_id: int | None = None
    display_name_colors: DisplayNameColors = []
    profile_effect_id: Snowflake | None = None
    profile_frame_sku_id: Snowflake | None = None
    theme_colors: ThemeColors | None = None
    typing_indicator_style: TypingIndicatorInput | None = None
    badge_settings: BadgeSettingsInput | None = None


class ShareBundle(msgspec.Struct, kw_only=True):
    """A share file: a profile plus enough to recognise the format."""

    kind: Literal["discord-profile-store-share"]
    version: int
    name: str = "Shared profile"
    profile: SharedProfile


_decoder = msgspec.json.Decoder(ShareBundle)


def build_bundle(profile: Profile, groups: set[str]) -> bytes:
    """Encode the chosen parts of a snapshot as a share file.

    Parameters
    ----------
    profile : Profile
        The snapshot to share.
    groups : set of str
        Keys of the :data:`SHARE_GROUPS` to include.

    Returns
    -------
    bytes
        Indented JSON, ready to download.
    """
    chosen = [group for group in SHARE_GROUPS if group.key in groups]
    values = {field: getattr(profile, field) for group in chosen for field in (*group.fields, *group.images)}
    if (style := values.get("typing_indicator_style")) is not None:
        values["typing_indicator_style"] = msgspec.convert(style, TypingIndicatorInput)
    if (badges := values.get("badge_settings")) is not None:
        values["badge_settings"] = msgspec.convert(badges, BadgeSettingsInput)
    bundle = ShareBundle(kind=BUNDLE_KIND, version=BUNDLE_VERSION, name=profile.name, profile=SharedProfile(**values))
    return msgspec.json.format(msgspec.json.encode(bundle), indent=2)


def parse_bundle(raw: bytes) -> dict[str, Any]:
    """Read a share file into snapshot fields.

    Raises
    ------
    ValueError
        If it isn't a valid share file from this version of the app.
    """
    try:
        bundle = _decoder.decode(raw)
    except msgspec.ValidationError as exc:
        if b'"kind"' not in raw:
            raise ValueError("This file isn't a Profile Store share bundle.") from exc
        raise ValueError(f"Malformed share bundle: {exc}") from exc
    except msgspec.DecodeError as exc:
        raise ValueError("This file isn't a Profile Store share bundle.") from exc
    if bundle.version != BUNDLE_VERSION:
        raise ValueError("This share bundle was made by an incompatible app version.")
    fields = msgspec.structs.asdict(bundle.profile)
    if (style := bundle.profile.typing_indicator_style) is not None:
        fields["typing_indicator_style"] = style.to_stored()
    if (badges := bundle.profile.badge_settings) is not None:
        fields["badge_settings"] = badges.to_stored()
    return fields
