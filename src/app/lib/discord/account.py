import asyncio
import contextlib
import logging
import time
from typing import Any, Self, overload
lazy from collections.abc import Awaitable, Callable, Mapping

import msgspec

from app.lib.discord.errors import DiscordError, DiscordHTTPError
from app.lib.discord.http import CDN_ROOT, DiscordHTTP, Method, RawResponse
from app.lib.discord.models import (
    BadgeSettings,
    CurrentUser,
    GuildMember,
    GuildProfile,
    Note,
    PartialGuild,
    RecentAvatars,
    UserBadge,
    UserBadges,
    UserProfile,
)
from app.lib.discord.parsing import (
    extract_collectibles,
    extract_extra,
    extract_member_profile,
    format_display_style,
    format_theme_colors,
    format_typing_style,
    image_data_uri,
    parse_color,
)
from app.lib.discord.types import (
    CollectibleOptions,
    CurrentTag,
    Guild,
    MemberProfile,
    ProfileChange,
    RecentAvatar,
    TaggedGuild,
)
lazy from app.config import DiscordConfig

logger = logging.getLogger(__name__)

REMOVE = "__remove__"
"""Form value meaning "unequip this collectible"."""

_APPLY_FIELD_MAP: dict[str, tuple[str, str]] = {
    "global_name": ("global_name", "Display name"),
    "nick": ("nick", "Server nickname"),
    "bio": ("bio", "Bio"),
    "pronouns": ("pronouns", "Pronouns"),
    "accent_color": ("accent_color", "Banner colour"),
    "avatar": ("avatar", "Avatar"),
    "banner": ("banner", "Banner"),
    "avatar_decoration_id": ("avatar_decoration_sku_id", "Avatar decoration"),
    "avatar_decoration_sku_id": ("avatar_decoration_sku_id", "Avatar decoration"),
    "nameplate_id": ("nameplate_sku_id", "Nameplate"),
    "nameplate_sku_id": ("nameplate_sku_id", "Nameplate"),
    "display_name_font_id": ("display_name", "Display name style"),
    "display_name_effect_id": ("display_name", "Display name style"),
    "display_name_colors": ("display_name", "Display name style"),
    "typing_indicator_style": ("typing_indicator", "Typing indicator"),
    "profile_effect_id": ("profile_effect_id", "Profile effect"),
    "profile_frame_sku_id": ("profile_frame_sku_id", "Profile frame"),
    "theme_colors": ("theme_colors", "Theme colours"),
}


class ApplyFieldError(msgspec.Struct, frozen=True):
    """One field Discord rejected during ``apply``."""

    field: str
    label: str
    message: str


class ApplyRejectedError(Exception):
    """Discord rejected one or more specific fields during ``apply``."""

    def __init__(self, fields: list[ApplyFieldError]) -> None:
        super().__init__(", ".join(f"{f.label}: {f.message}" for f in fields))
        self.fields = fields


_APPLY_MESSAGE_HINTS: tuple[tuple[str, str, str], ...] = (
    ("display name style", "display_name", "Display name style"),
    ("avatar decoration", "avatar_decoration_sku_id", "Avatar decoration"),
    ("avatar", "avatar", "Avatar"),
    ("banner", "banner", "Banner"),
    ("nameplate", "nameplate_sku_id", "Nameplate"),
    ("profile effect", "profile_effect_id", "Profile effect"),
    ("profile frame", "profile_frame_sku_id", "Profile frame"),
    ("theme color", "theme_colors", "Theme colours"),
    ("theme colour", "theme_colors", "Theme colours"),
    ("nickname", "nick", "Nickname"),
    ("typing indicator", "typing_indicator", "Typing indicator"),
)


def _to_rejected_fields(exc: DiscordHTTPError) -> list[ApplyFieldError]:
    if not (400 <= exc.status < 500):
        return []
    seen: dict[str, ApplyFieldError] = {}
    for key, msg in exc.field_errors().items():
        mapped = _APPLY_FIELD_MAP.get(key)
        if mapped is None:
            continue
        field, label = mapped
        if field not in seen:
            seen[field] = ApplyFieldError(field=field, label=label, message=msg)
    if not seen:
        lowered = exc.message.lower()
        for needle, field, label in _APPLY_MESSAGE_HINTS:
            if needle in lowered:
                seen[field] = ApplyFieldError(field=field, label=label, message=exc.user_message)
                break
    if seen:
        logger.warning("Discord rejected apply fields %s", [f.field for f in seen.values()], exc_info=exc)
    return list(seen.values())


class ProfileEdit(msgspec.Struct, frozen=True, kw_only=True):
    """A live edit of the global profile. ``None`` means "leave it alone"."""

    global_name: str | None = None
    bio: str | None = None
    accent_color: str | None = None
    note: str | None = None
    avatar: bytes | None = None
    avatar_id: str | None = None
    remove_avatar: bool = False
    banner: bytes | None = None
    remove_banner: bool = False
    pronouns: str | None = None
    nameplate_sku_id: str | None = None
    avatar_decoration_sku_id: str | None = None
    update_display_name: bool = False
    display_name_font_id: int | None = None
    display_name_effect_id: int | None = None
    display_name_colors: list[str] | None = None
    profile_effect_id: str | None = None
    profile_frame_sku_id: str | None = None
    update_theme_colors: bool = False
    theme_colors: list[int] | None = None
    update_tag: bool = False
    tag_guild_id: str | None = None
    update_typing_indicator: bool = False
    typing_indicator_style: dict[str, Any] | None = None
    """Already validated; ``None`` resets it to Discord's default."""
    badge_settings: dict[str, Any] | None = None
    """Already validated ``{display_order, hidden_badges}``; ``None`` leaves badges alone."""


class _Cached[T]:
    """A single value that expires ``ttl`` seconds after it was loaded."""

    __slots__ = ("_loaded_at", "_ttl", "_value")

    def __init__(self, ttl: float) -> None:
        self._ttl = ttl
        self._value: T | None = None
        self._loaded_at = 0.0

    async def get(self, load: Callable[[], Awaitable[T]], *, refresh: bool = False) -> T:
        if refresh or self._value is None or time.monotonic() - self._loaded_at >= self._ttl:
            self._value = await load()
            self._loaded_at = time.monotonic()
        return self._value

    def clear(self) -> None:
        self._value = None


class DiscordAccount:
    """One user's Discord account, driven over REST with their own token.

    There's no gateway connection and no per-user HTTP session: requests go
    through the shared :class:`DiscordHTTP`. What's kept per user is the
    token, the last ``/users/@me`` object and a few short-lived caches, so
    holding thousands of these is cheap.

    Create one with :meth:`login`.

    Parameters
    ----------
    http : DiscordHTTP
        The shared client.
    token : str
        The user's token. Never logged or returned.
    user : CurrentUser
        The account's ``/users/@me`` object.
    config : DiscordConfig
        Cache lifetimes.
    """

    def __init__(self, http: DiscordHTTP, token: str, user: CurrentUser, config: DiscordConfig) -> None:
        self._http = http
        self._token = token
        self.me = user
        self.extra = extract_extra(user)
        self.pending_snapshot: dict[str, Any] | None = None
        """The profile as it was before the last live edit, so it can be saved."""

        self._guilds = _Cached[list[Guild]](config.guild_cache_ttl_seconds)
        self._tagged_guilds = _Cached[list[TaggedGuild]](config.guild_cache_ttl_seconds)
        self._collectibles = _Cached[CollectibleOptions](config.profile_options_cache_ttl_seconds)
        self._recent_avatars = _Cached[list[RecentAvatar]](config.profile_options_cache_ttl_seconds)
        self._badges = _Cached[list[UserBadge]](config.profile_options_cache_ttl_seconds)
        self._badge_settings = _Cached[BadgeSettings](config.profile_options_cache_ttl_seconds)
        self._member_ttl = config.profile_options_cache_ttl_seconds
        self._members: dict[str, tuple[float, MemberProfile]] = {}
        self._prefetch: asyncio.Task[None] | None = None

    def __repr__(self) -> str:
        return f"<DiscordAccount id={self.me.id} username={self.me.username!r}>"

    @classmethod
    async def login(cls, http: DiscordHTTP, token: str, config: DiscordConfig, *, prefetch: bool = True) -> Self:
        """Check a token and load the account behind it.

        Parameters
        ----------
        http : DiscordHTTP
            The shared client.
        token : str
            The user token.
        config : DiscordConfig
            Cache lifetimes.
        prefetch : bool
            Start loading the server tag list in the background, since it
            takes one request per server.

        Raises
        ------
        DiscordError
            If Discord rejects the token or can't be reached.
        """
        user = await http.request(token, "GET", "/users/@me", type=CurrentUser)
        account = cls(http, token, user, config)
        await account._load_profile()
        if prefetch:
            account._prefetch = asyncio.create_task(account._prefetch_tags())
        return account

    async def close(self) -> None:
        """Stop background work. The token is dropped with the object."""
        if self._prefetch is not None and not self._prefetch.done():
            self._prefetch.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._prefetch
        self._prefetch = None

    @overload
    async def _request[T](self, method: Method, path: str, *, type: type[T], **kwargs: Any) -> T: ...

    @overload
    async def _request(self, method: Method, path: str, **kwargs: Any) -> Any: ...

    async def _request(self, method: Method, path: str, **kwargs: Any) -> Any:
        return await self._http.request(self._token, method, path, **kwargs)

    async def inspect(self, endpoint: str, params: list[tuple[str, str]]) -> RawResponse:
        """GET an endpoint as this account and return the raw response.

        For the API console. Deciding which endpoints are allowed is the
        caller's job; this only makes sure the token itself can never come
        back in the response.

        Parameters
        ----------
        endpoint : str
            A path such as ``/users/@me``.
        params : list of (str, str)
            Query parameters.

        Raises
        ------
        ValueError
            If the endpoint isn't a plain API path.
        DiscordUnavailableError
            If Discord couldn't be reached.
        """
        response = await self._http.raw(self._token, "GET", endpoint, params=params)
        if self._token.encode() in response.body:
            response = msgspec.structs.replace(
                response, body=response.body.replace(self._token.encode(), b"[redacted]")
            )
        return response

    async def _prefetch_tags(self) -> None:
        try:
            await self.tagged_guilds(refresh=True)
        except DiscordError as exc:
            logger.info("Couldn't prefetch server tags: %s", exc)

    async def _load_profile(self) -> None:
        try:
            profile = await self._request("GET", f"/users/{self.me.id}/profile", type=UserProfile)
        except DiscordError as exc:
            logger.info("Couldn't load the profile effect and badges: %s", exc)
            profile = None
        self.extra = extract_extra(self.me, profile)

    def _set_user(self, user: CurrentUser) -> None:
        # /users/@me never includes the profile effect, profile frame, theme colors or badges.
        self.me = user
        self.extra = msgspec.structs.replace(
            extract_extra(user),
            profile_effect_id=self.extra.profile_effect_id,
            profile_frame_sku_id=self.extra.profile_frame_sku_id,
            theme_colors=self.extra.theme_colors,
            badges=self.extra.badges,
        )

    async def _patch_profile(self, payload: dict[str, Any]) -> None:
        await self._request("PATCH", "/users/@me/profile", json=payload)
        updates: dict[str, Any] = {}
        if "profile_effect_id" in payload:
            updates["profile_effect_id"] = payload["profile_effect_id"]
        if "profile_frame_sku_id" in payload:
            updates["profile_frame_sku_id"] = payload["profile_frame_sku_id"]
        if "theme_colors" in payload:
            updates["theme_colors"] = payload["theme_colors"] or None
        if updates:
            self.extra = msgspec.structs.replace(self.extra, **updates)

    async def refresh(self) -> None:
        """Reload the user, profile effect and badges from Discord."""
        self.me = await self._request("GET", "/users/@me", type=CurrentUser)
        await self._load_profile()
        self._collectibles.clear()
        self._recent_avatars.clear()
        self._badges.clear()
        self._badge_settings.clear()

    async def read_avatar(self) -> bytes | None:
        """Download the current avatar image."""
        return await self._http.read_cdn(self.me.avatar_url) if self.me.avatar_url else None

    async def read_banner(self) -> bytes | None:
        """Download the current banner image."""
        return await self._http.read_cdn(self.me.banner_url) if self.me.banner_url else None

    async def read_decoration(self) -> bytes | None:
        """Download the current avatar decoration image."""
        return await self._http.read_cdn(self.me.decoration_url) if self.me.decoration_url else None

    async def note(self) -> str | None:
        """Fetch the note on your own profile, which Discord keeps per viewer."""
        try:
            return (await self._request("GET", f"/users/@me/notes/{self.me.id}", type=Note)).note
        except DiscordHTTPError as exc:
            if exc.status == 404:
                return None
            raise

    async def set_note(self, note: str) -> None:
        """Replace the note on your own profile."""
        await self._request("PUT", f"/users/@me/notes/{self.me.id}", json={"note": note})

    async def collectibles(self) -> CollectibleOptions:
        """List the avatar decorations, nameplates and profile effects owned.

        Failures give empty lists, since the page still works without them.
        """

        async def load() -> CollectibleOptions:
            try:
                purchases = await self._request(
                    "GET", "/users/@me/collectibles-purchases", params={"variants_return_style": "2"}
                )
            except DiscordError as exc:
                logger.info("Couldn't load collectibles: %s", exc)
                return CollectibleOptions()
            return extract_collectibles(purchases)

        return await self._collectibles.get(load)

    async def recent_avatars(self) -> list[RecentAvatar]:
        """List the last avatars Discord keeps, to switch back to one quickly."""

        async def load() -> list[RecentAvatar]:
            try:
                data = await self._request("GET", "/users/@me/avatars", type=RecentAvatars)
            except DiscordError as exc:
                logger.info("Couldn't load recent avatars: %s", exc)
                return []
            return [
                RecentAvatar(
                    id=avatar.id,
                    storage_hash=avatar.storage_hash,
                    description=avatar.description,
                    url=(
                        f"{CDN_ROOT}/avatars/{self.me.id}/archived/{avatar.id}/"
                        f"{avatar.storage_hash}.webp?size=128&animated=true"
                    ),
                )
                for avatar in data.avatars
                if avatar.id and avatar.storage_hash
            ]

        return await self._recent_avatars.get(load)

    async def owned_badges(self) -> list[UserBadge]:
        """List the badges the account owns, in Discord's catalog order."""

        async def load() -> list[UserBadge]:
            data = await self._request("GET", "/users/@me/badges", type=UserBadges)
            return [badge for badge in data.badges if badge.owned]

        return await self._badges.get(load)

    async def badge_settings(self) -> BadgeSettings:
        """Return which badges show, in order, and which are hidden.

        ``GET /users/@me/badges/settings`` isn't confirmed to exist. Without
        it the settings are rebuilt from the badge list: its ``hidden``
        flags are exact, but the shown badges come in catalog order.
        """

        async def load() -> BadgeSettings:
            try:
                return await self._request("GET", "/users/@me/badges/settings", type=BadgeSettings)
            except DiscordHTTPError as exc:
                if exc.status not in {404, 405}:
                    raise
            owned = await self.owned_badges()
            return BadgeSettings(
                display_order=[b.badge_id for b in owned if not b.hidden],
                hidden_badges=[b.badge_id for b in owned if b.hidden],
            )

        return await self._badge_settings.get(load)

    async def _fit_badges(self, settings: Mapping[str, Any]) -> BadgeSettings:
        """Keep only badges the account owns, so another account's settings apply cleanly."""
        owned = {badge.badge_id for badge in await self.owned_badges()}
        return BadgeSettings(
            display_order=[i for i in settings.get("display_order") or [] if i in owned],
            hidden_badges=[i for i in settings.get("hidden_badges") or [] if i in owned],
        )

    async def set_badge_settings(self, settings: BadgeSettings) -> BadgeSettings:
        """Replace the badge order and hidden badges; returns what Discord kept."""
        saved = await self._request(
            "PATCH", "/users/@me/badges/settings", json=msgspec.to_builtins(settings), type=BadgeSettings
        )
        self._badges.clear()
        self._badge_settings.clear()
        return saved

    async def _stored_badge_settings(self) -> dict[str, Any] | None:
        try:
            return msgspec.to_builtins(await self.badge_settings())
        except DiscordError as exc:
            logger.info("Couldn't load badge settings: %s", exc)
            return None

    async def guilds(self) -> list[Guild]:
        """List the servers the account is in, sorted by name."""

        async def load() -> list[Guild]:
            partials = await self._request(
                "GET", "/users/@me/guilds", params={"with_counts": "false"}, type=list[PartialGuild]
            )
            guilds = [Guild(id=g.id, name=g.name, icon_url=g.icon_url) for g in partials]
            return sorted(guilds, key=lambda guild: guild.name.casefold())

        return await self._guilds.get(load)

    async def tagged_guilds(self, *, refresh: bool = False) -> list[TaggedGuild]:
        """Servers that offer a tag. Costs one request per server, so it's cached."""

        async def load() -> list[TaggedGuild]:
            tagged: list[TaggedGuild] = []
            for guild in await self.guilds():
                try:
                    profile = await self._request("GET", f"/guilds/{guild.id}/profile", type=GuildProfile)
                except DiscordHTTPError as exc:
                    logger.debug("No guild profile for %s: %s", guild.id, exc)
                    continue
                if profile.tag is not None:
                    tagged.append(
                        TaggedGuild(
                            id=guild.id,
                            name=guild.name,
                            tag=profile.tag,
                            icon_url=guild.icon_url,
                            badge_url=profile.badge_url,
                        )
                    )
            return tagged

        return await self._tagged_guilds.get(load, refresh=refresh)

    async def current_tag(self) -> CurrentTag | None:
        """Return the server tag being worn, with the server's name if it's known."""
        primary = self.me.primary_guild
        if primary is None or primary.identity_guild_id is None or primary.tag is None:
            return None
        guild_id = primary.identity_guild_id
        name = next((g.name for g in await self._cached_guilds() if g.id == guild_id), None)
        if name is None:
            try:
                name = (await self._request("GET", f"/guilds/{guild_id}/profile", type=GuildProfile)).name
            except DiscordError:
                name = None
        return CurrentTag(id=guild_id, name=name or guild_id, tag=primary.tag, badge_url=primary.badge_url)

    async def _cached_guilds(self) -> list[Guild]:
        try:
            return await self.guilds()
        except DiscordError:
            return []

    async def set_tag(self, guild_id: str | None) -> None:
        """Wear a server's tag, or take it off with ``None``."""
        user = await self._request(
            "PUT",
            "/users/@me/clan",
            json={"identity_guild_id": guild_id, "identity_enabled": guild_id is not None},
            type=CurrentUser,
        )
        self._set_user(user)

    async def _patch_me(self, payload: dict[str, Any]) -> None:
        self._set_user(await self._request("PATCH", "/users/@me", json=payload, type=CurrentUser))

    async def snapshot(self, *, include_media: bool = True, current_tag: CurrentTag | None = None) -> dict[str, Any]:
        """Capture the live profile, shaped like a saved snapshot's columns.

        Parameters
        ----------
        include_media : bool
            Download the avatar, decoration and banner. When false they're
            ``b"present"`` placeholders, which is enough to render the page.
        current_tag : CurrentTag, optional
            Pass it when it's already known to save a lookup.
        """
        me, extra = self.me, self.extra
        tag = current_tag or await self.current_tag()

        async def media(url: str | None) -> bytes | None:
            if url is None:
                return None
            return await self._http.read_cdn(url) if include_media else b"present"

        avatar, decoration, banner, note, badge_settings = await asyncio.gather(
            media(me.avatar_url),
            media(me.decoration_url),
            media(me.banner_url),
            self.note(),
            self._stored_badge_settings(),
        )
        colors = extra.display_name_colors
        return {
            "username": me.username,
            "global_name": me.global_name,
            "avatar": avatar,
            "avatar_decoration": decoration,
            "banner": banner,
            "accent_color": me.accent_hex,
            "bio": me.bio or None,
            "note": note,
            "tag_guild_id": tag.id if tag else None,
            "tag_text": tag.tag if tag else None,
            "tag_badge_url": tag.badge_url if tag else None,
            "pronouns": extra.pronouns,
            "nameplate_sku_id": extra.nameplate_sku_id,
            "nameplate_asset": extra.nameplate_asset,
            "nameplate_label": extra.nameplate_label,
            "nameplate_palette": extra.nameplate_palette,
            "nameplate_expires_at": extra.nameplate_expires_at,
            "avatar_decoration_sku_id": extra.avatar_decoration_sku_id,
            "avatar_decoration_asset": extra.avatar_decoration_asset,
            "display_name_font_id": extra.display_name_font_id,
            "display_name_effect_id": extra.display_name_effect_id,
            "display_name_colors": list(colors),
            "profile_effect_id": extra.profile_effect_id,
            "profile_frame_sku_id": extra.profile_frame_sku_id,
            "theme_colors": list(extra.theme_colors) if extra.theme_colors else None,
            "typing_indicator_style": extra.typing_indicator_style,
            "badges": msgspec.to_builtins(extra.badges),
            "badge_settings": badge_settings,
        }

    async def apply(self, profile: Mapping[str, Any], *, exclude: set[str] | frozenset[str] = frozenset()) -> list[str]:
        """Make the live profile match a saved snapshot.

        Only fields that differ are sent, in a single ``PATCH /users/@me``
        where possible. A snapshot without an avatar, banner or accent colour
        leaves the live one alone rather than clearing it. The decoration is
        applied by its SKU; the stored image is only a preview.

        Parameters
        ----------
        profile : Mapping
            A snapshot's columns, e.g. ``Profile.to_dict()``.
        exclude : set of str, optional
            Field keys to skip (e.g. ``{"banner"}`` when rate-limited).

        Returns
        -------
        list of str
            Fields Discord accepted the request for but didn't actually
            change. Some newer fields are silently ignored for some accounts.
        """
        me, extra = self.me, self.extra
        payload: dict[str, Any] = {}

        if "global_name" not in exclude and profile["global_name"] != me.global_name:
            payload["global_name"] = profile["global_name"]
        if "bio" not in exclude and (profile["bio"] or None) != (me.bio or None):
            payload["bio"] = profile["bio"] or ""
        if "accent_color" not in exclude and profile["accent_color"] and profile["accent_color"] != me.accent_hex:
            payload["accent_color"] = parse_color(profile["accent_color"])
        if "avatar" not in exclude and profile["avatar"] and profile["avatar"] != await self.read_avatar():
            payload["avatar"] = image_data_uri(profile["avatar"])
        if "banner" not in exclude and profile["banner"] and profile["banner"] != await self.read_banner():
            payload["banner"] = image_data_uri(profile["banner"])
        if "pronouns" not in exclude and profile["pronouns"] != extra.pronouns:
            payload["pronouns"] = profile["pronouns"] or ""
        if (
            "avatar_decoration_sku_id" not in exclude
            and profile["avatar_decoration_sku_id"] != extra.avatar_decoration_sku_id
        ):
            payload["avatar_decoration_id"] = payload["avatar_decoration_sku_id"] = profile["avatar_decoration_sku_id"]
        if "nameplate_sku_id" not in exclude and profile["nameplate_sku_id"] != extra.nameplate_sku_id:
            payload["nameplate_id"] = payload["nameplate_sku_id"] = profile["nameplate_sku_id"]
        font_id = profile["display_name_font_id"]
        effect_id = profile["display_name_effect_id"]
        colors = [] if (font_id is None and effect_id is None) else list(profile.get("display_name_colors") or [])
        if "display_name" not in exclude and (
            font_id != extra.display_name_font_id
            or effect_id != extra.display_name_effect_id
            or colors != extra.display_name_colors
        ):
            payload["display_name_font_id"] = font_id
            payload["display_name_effect_id"] = effect_id
            payload["display_name_colors"] = colors or None
        typing_style = profile.get("typing_indicator_style")
        if "typing_indicator" not in exclude and typing_style != extra.typing_indicator_style:
            payload["typing_indicator_style"] = typing_style

        note = profile["note"]
        if "note" not in exclude and note is not None and note != await self.note():
            await self.set_note(note)
        if payload:
            try:
                await self._patch_me(payload)
            except DiscordHTTPError as exc:
                if rejected := _to_rejected_fields(exc):
                    raise ApplyRejectedError(rejected) from exc
                raise

        current_tag = await self.current_tag()
        if "tag_guild_id" not in exclude and profile["tag_guild_id"] != (current_tag.id if current_tag else None):
            try:
                await self.set_tag(profile["tag_guild_id"])
            except DiscordHTTPError as exc:
                if 400 <= exc.status < 500:
                    raise ApplyRejectedError(
                        [ApplyFieldError(field="tag_guild_id", label="Server tag", message=exc.user_message)]
                    ) from exc
                raise

        profile_payload: dict[str, Any] = {}
        if "profile_effect_id" not in exclude and profile["profile_effect_id"] != self.extra.profile_effect_id:
            profile_payload["profile_effect_id"] = profile["profile_effect_id"]
        if (
            "profile_frame_sku_id" not in exclude
            and profile.get("profile_frame_sku_id") != self.extra.profile_frame_sku_id
        ):
            profile_payload["profile_frame_sku_id"] = profile.get("profile_frame_sku_id")
        stored_theme = list(profile["theme_colors"]) if profile.get("theme_colors") else None
        if (
            "theme_colors" not in exclude
            and stored_theme is not None
            and len(stored_theme) == 2
            and stored_theme != self.extra.theme_colors
            and me.can_edit_theme_colors
        ):
            profile_payload["theme_colors"] = stored_theme
        if profile_payload:
            try:
                await self._patch_profile(profile_payload)
            except DiscordHTTPError as exc:
                if rejected := _to_rejected_fields(exc):
                    raise ApplyRejectedError(rejected) from exc
                raise

        ignored = self._ignored(payload)
        if (
            "badges" not in exclude
            and (stored := profile.get("badge_settings")) is not None
            and not await self._apply_badges(stored)
        ):
            ignored.append("Badges")
        return ignored

    async def _apply_badges(self, stored: Mapping[str, Any]) -> bool:
        """Apply saved badge settings if they differ; false if Discord didn't keep them."""
        wanted = await self._fit_badges(stored)
        if wanted == await self.badge_settings():
            return True
        saved = await self.set_badge_settings(wanted)
        if saved != wanted:
            logger.info("Discord changed the badge settings for %s", self.me.id)
            return False
        return True

    def _ignored(self, payload: Mapping[str, Any]) -> list[str]:
        """Name the fields of a ``PATCH /users/@me`` that didn't stick."""
        ignored: list[str] = []
        if (
            "typing_indicator_style" in payload
            and payload["typing_indicator_style"] != self.extra.typing_indicator_style
        ):
            logger.info("Discord ignored the typing indicator style for %s", self.me.id)
            ignored.append("Typing indicator")
        return ignored

    async def edit(self, edit: ProfileEdit) -> list[ProfileChange]:
        """Apply a live edit and describe what changed.

        Raises
        ------
        ValueError
            For a banner without Nitro, a bad colour, or a server tag the
            account can't wear.
        DiscordError
            If Discord rejects the change.
        """
        me, extra = self.me, self.extra
        options = await self.collectibles()
        decoration_names = {item.sku_id: item.name for item in options.decorations}
        nameplate_names = {item.sku_id: item.name for item in options.nameplates}
        effect_names = {item.id: item.name for item in options.profile_effects}
        frame_names = {item.sku_id: item.name for item in options.profile_frames}
        payload: dict[str, Any] = {}
        profile_payload: dict[str, Any] = {}
        changes: list[ProfileChange] = []

        if edit.global_name is not None and edit.global_name != (me.global_name or ""):
            payload["global_name"] = edit.global_name or None
            changes.append(ProfileChange("Display name", me.global_name, edit.global_name or None))
        if edit.bio is not None and edit.bio != (me.bio or ""):
            payload["bio"] = edit.bio
            changes.append(ProfileChange("Bio", me.bio or None, edit.bio or None))
        if edit.accent_color is not None:
            accent = parse_color(edit.accent_color)
            if accent != me.accent_color:
                payload["accent_color"] = accent
                changes.append(ProfileChange("Accent color", me.accent_hex, f"#{accent:06x}"))

        if edit.avatar is not None:
            payload["avatar"] = image_data_uri(edit.avatar)
            changes.append(ProfileChange("Avatar", None, "(updated)"))
        elif edit.avatar_id is not None:
            payload["avatar_id"] = edit.avatar_id
            changes.append(ProfileChange("Avatar", None, "(recent avatar)"))
        elif edit.remove_avatar and me.avatar is not None:
            payload["avatar"] = None
            changes.append(ProfileChange("Avatar", "(set)", None))

        if edit.banner is not None:
            if not me.can_set_banner:
                raise ValueError("Setting a profile banner requires Discord Nitro (Classic or above).")
            payload["banner"] = image_data_uri(edit.banner)
            changes.append(ProfileChange("Banner", None, "(updated)"))
        elif edit.remove_banner and me.banner is not None:
            payload["banner"] = None
            changes.append(ProfileChange("Banner", "(set)", None))

        if edit.pronouns is not None and edit.pronouns != (extra.pronouns or ""):
            payload["pronouns"] = edit.pronouns
            changes.append(ProfileChange("Pronouns", extra.pronouns, edit.pronouns or None))

        current_decoration = extra.avatar_decoration_sku_id
        if edit.avatar_decoration_sku_id == REMOVE:
            if current_decoration is not None:
                payload["avatar_decoration_id"] = payload["avatar_decoration_sku_id"] = None
                old = decoration_names.get(current_decoration, "Equipped decoration")
                changes.append(ProfileChange("Avatar decoration", old, None))
        elif edit.avatar_decoration_sku_id not in (None, current_decoration):
            sku = edit.avatar_decoration_sku_id
            payload["avatar_decoration_id"] = payload["avatar_decoration_sku_id"] = sku
            changes.append(
                ProfileChange(
                    "Avatar decoration",
                    decoration_names.get(current_decoration or "", "None"),
                    decoration_names.get(sku, f"SKU {sku}"),
                )
            )

        current_nameplate = extra.nameplate_sku_id
        if edit.nameplate_sku_id == REMOVE:
            if current_nameplate is not None:
                payload["nameplate_id"] = payload["nameplate_sku_id"] = None
                old = nameplate_names.get(current_nameplate, "Equipped nameplate")
                changes.append(ProfileChange("Nameplate", old, None))
        elif edit.nameplate_sku_id not in (None, current_nameplate):
            sku = edit.nameplate_sku_id
            payload["nameplate_id"] = payload["nameplate_sku_id"] = sku
            changes.append(
                ProfileChange(
                    "Nameplate",
                    nameplate_names.get(current_nameplate or "", "None"),
                    nameplate_names.get(sku, f"SKU {sku}"),
                )
            )

        new_colors = (
            [parse_color(c) for c in edit.display_name_colors] if edit.display_name_colors is not None else None
        )
        font = edit.display_name_font_id if edit.update_display_name else (
            edit.display_name_font_id if edit.display_name_font_id is not None else extra.display_name_font_id
        )
        effect = edit.display_name_effect_id if edit.update_display_name else (
            edit.display_name_effect_id if edit.display_name_effect_id is not None else extra.display_name_effect_id
        )
        colors = [] if (font is None and effect is None) else (new_colors if new_colors is not None else extra.display_name_colors)
        style_changed = (
            font != extra.display_name_font_id
            or effect != extra.display_name_effect_id
            or colors != extra.display_name_colors
        )
        if style_changed and not me.can_style_display_name:
            changes.append(ProfileChange("Display name style", None, "Requires Discord Nitro tier 2"))
        elif style_changed:
            payload |= {
                "display_name_font_id": font,
                "display_name_effect_id": effect,
                "display_name_colors": colors or None,
            }
            changes.append(
                ProfileChange(
                    "Display name style",
                    format_display_style(
                        extra.display_name_font_id, extra.display_name_effect_id, extra.display_name_colors
                    ),
                    format_display_style(font, effect, colors),
                )
            )

        current_effect = extra.profile_effect_id
        if edit.profile_effect_id == REMOVE:
            if current_effect is not None:
                profile_payload["profile_effect_id"] = None
                old = effect_names.get(current_effect, "Equipped profile effect")
                changes.append(ProfileChange("Profile effect", old, None))
        elif edit.profile_effect_id not in (None, current_effect):
            profile_payload["profile_effect_id"] = edit.profile_effect_id
            changes.append(
                ProfileChange(
                    "Profile effect",
                    effect_names.get(current_effect or "", "None"),
                    effect_names.get(edit.profile_effect_id, f"Effect {edit.profile_effect_id}"),
                )
            )

        current_frame = extra.profile_frame_sku_id
        if edit.profile_frame_sku_id == REMOVE:
            if current_frame is not None:
                profile_payload["profile_frame_sku_id"] = None
                old = frame_names.get(current_frame, "Equipped profile frame")
                changes.append(ProfileChange("Profile frame", old, None))
        elif edit.profile_frame_sku_id not in (None, current_frame):
            sku = edit.profile_frame_sku_id
            profile_payload["profile_frame_sku_id"] = sku
            changes.append(
                ProfileChange(
                    "Profile frame",
                    frame_names.get(current_frame or "", "None"),
                    frame_names.get(sku, f"SKU {sku}"),
                )
            )

        if edit.update_theme_colors and edit.theme_colors is not None and edit.theme_colors != extra.theme_colors:
            if not me.can_edit_theme_colors:
                raise ValueError("Profile theme colours require Discord Nitro.")
            profile_payload["theme_colors"] = list(edit.theme_colors)
            changes.append(
                ProfileChange(
                    "Theme colours",
                    format_theme_colors(extra.theme_colors),
                    format_theme_colors(edit.theme_colors),
                )
            )

        if edit.update_typing_indicator and edit.typing_indicator_style != extra.typing_indicator_style:
            payload["typing_indicator_style"] = edit.typing_indicator_style
            changes.append(
                ProfileChange(
                    "Typing indicator",
                    format_typing_style(extra.typing_indicator_style),
                    format_typing_style(edit.typing_indicator_style),
                )
            )

        if edit.badge_settings is not None:
            changes.extend(await self._edit_badges(edit.badge_settings))

        if edit.note is not None:
            current_note = await self.note()
            if edit.note != (current_note or ""):
                await self.set_note(edit.note)
                changes.append(ProfileChange("Note", current_note, edit.note or None))

        if payload:
            await self._patch_me(payload)
        for field in self._ignored(payload):
            changes = [c for c in changes if c.field != field]
            changes.append(ProfileChange(field, None, "Not saved: Discord ignored it for this account"))
        if profile_payload:
            await self._patch_profile(profile_payload)
        if edit.update_tag:
            changes.extend(await self._edit_tag(edit.tag_guild_id))
        return changes

    async def _edit_badges(self, settings: Mapping[str, Any]) -> list[ProfileChange]:
        before = await self.badge_settings()
        wanted = await self._fit_badges(settings)
        if wanted == before:
            return []
        if not self.me.can_edit_badges:
            raise ValueError("Hiding and reordering badges requires Discord Nitro.")
        names = {badge.badge_id: badge.name for badge in await self.owned_badges()}

        def describe(value: BadgeSettings) -> str:
            shown = ", ".join(names.get(i, f"Badge {i}") for i in value.display_order) or "none"
            return f"Shown: {shown}; {len(value.hidden_badges)} hidden"

        saved = await self.set_badge_settings(wanted)
        if saved != wanted:
            return [ProfileChange("Badges", describe(before), "Not saved: Discord changed or ignored it")]
        return [ProfileChange("Badges", describe(before), describe(saved))]

    async def _edit_tag(self, guild_id: str | None) -> list[ProfileChange]:
        current = await self.current_tag()
        if guild_id == (current.id if current else None):
            return []
        new_label = None
        if guild_id is not None:
            selected = next((g for g in await self.tagged_guilds() if g.id == guild_id), None)
            if selected is None:
                raise ValueError(
                    "That server tag is not available for the current account. "
                    "Refresh the tag list and choose a server again."
                )
            new_label = f"{selected.name} ({selected.tag})"
        await self.set_tag(guild_id)
        return [ProfileChange("Server tag", current.label if current else None, new_label)]

    async def member_profile(self, guild_id: str, *, refresh: bool = False) -> MemberProfile:
        """Fetch the account's profile overrides in one server.

        Cached briefly, so moving back and forth between pages doesn't spend
        rate limit. Pass ``refresh`` after applying or editing.
        """
        cached = self._members.get(guild_id)
        if not refresh and cached is not None and time.monotonic() - cached[0] < self._member_ttl:
            return cached[1]
        member = await self._request("GET", f"/users/@me/guilds/{guild_id}/member", type=GuildMember)
        try:
            guild_profile = await self._request(
                "GET", f"/users/{self.me.id}/profile", params={"guild_id": guild_id}, type=UserProfile
            )
        except DiscordError:
            guild_profile = None
        profile = extract_member_profile(member, guild_profile)
        self._members[guild_id] = (time.monotonic(), profile)
        return profile

    async def member_snapshot(self, guild_id: str) -> dict[str, Any]:
        """One server's profile, shaped like a saved layout, images included.

        Discord only returns image hashes for member profiles, so the avatar
        and banner are downloaded; a layout must be able to restore them.
        """
        member = await self.member_profile(guild_id)
        base = f"{CDN_ROOT}/guilds/{guild_id}/users/{self.me.id}"

        async def image(kind: str, image_hash: str | None, size: int) -> bytes | None:
            if image_hash is None:
                return None
            ext = "gif" if image_hash.startswith("a_") else "png"
            return await self._http.read_cdn(f"{base}/{kind}/{image_hash}.{ext}?size={size}")

        avatar, banner = await asyncio.gather(
            image("avatars", member.avatar, 1024), image("banners", member.banner, 512)
        )
        return msgspec.structs.asdict(member) | {"avatar": avatar, "banner": banner}

    async def _patch_member(self, guild_id: str, payload: dict[str, Any]) -> None:
        await self._request("PATCH", f"/guilds/{guild_id}/members/@me", json=payload)
        self._members.pop(guild_id, None)

    async def _patch_member_profile(self, guild_id: str, payload: dict[str, Any]) -> None:
        await self._request("PATCH", f"/guilds/{guild_id}/profile/@me", json=payload)
        self._members.pop(guild_id, None)

    async def apply_member_profile(
        self,
        guild_id: str,
        layout: Mapping[str, Any],
        *,
        exclude: set[str] | frozenset[str] = frozenset(),
    ) -> None:
        """Make one server's profile match a saved layout, sending only fields that differ.

        Any field in ``exclude`` is skipped (for example, a rate-limited avatar
        or banner).
        """
        current = await self.member_profile(guild_id, refresh=True)
        font_id = layout.get("display_name_font_id")
        effect_id = layout.get("display_name_effect_id")
        colors = [] if (font_id is None and effect_id is None) else list(layout.get("display_name_colors") or [])
        current_colors = (
            []
            if (current.display_name_font_id is None and current.display_name_effect_id is None)
            else list(current.display_name_colors or [])
        )
        decoration = layout.get("avatar_decoration_sku_id")
        nameplate = layout.get("nameplate_sku_id")
        avatar, banner = layout.get("avatar"), layout.get("banner")
        member_payload: dict[str, Any] = {}
        if "nick" not in exclude and layout.get("nick") != current.nick:
            member_payload["nick"] = layout.get("nick")
        if "bio" not in exclude and (layout.get("bio") or None) != (current.bio or None):
            member_payload["bio"] = layout.get("bio") or ""
        if "pronouns" not in exclude and (layout.get("pronouns") or None) != (current.pronouns or None):
            member_payload["pronouns"] = layout.get("pronouns") or ""
        if "avatar_decoration_sku_id" not in exclude and decoration != current.avatar_decoration_sku_id:
            member_payload["avatar_decoration_id"] = member_payload["avatar_decoration_sku_id"] = decoration
        if "nameplate_sku_id" not in exclude and nameplate != current.nameplate_sku_id:
            member_payload["collectibles"] = {"nameplate": {"sku_id": nameplate}}
        if "display_name" not in exclude and (
            font_id != current.display_name_font_id
            or effect_id != current.display_name_effect_id
            or colors != current_colors
        ):
            member_payload["display_name_font_id"] = font_id
            member_payload["display_name_effect_id"] = effect_id
            member_payload["display_name_colors"] = colors or None
        if "avatar" not in exclude and (avatar or current.avatar is not None):
            member_payload["avatar"] = image_data_uri(avatar) if avatar else None
        if "banner" not in exclude and (banner or current.banner is not None):
            member_payload["banner"] = image_data_uri(banner) if banner else None
        if member_payload:
            try:
                await self._patch_member(guild_id, member_payload)
            except DiscordHTTPError as exc:
                if rejected := _to_rejected_fields(exc):
                    raise ApplyRejectedError(rejected) from exc
                raise

        accent = layout.get("accent_color")
        member_profile_payload: dict[str, Any] = {}
        if "accent_color" not in exclude and accent != current.accent_color:
            member_profile_payload["accent_color"] = parse_color(accent) if accent else None
        if "profile_effect_id" not in exclude and layout.get("profile_effect_id") != current.profile_effect_id:
            member_profile_payload["profile_effect_id"] = layout.get("profile_effect_id")
        if (
            "profile_frame_sku_id" not in exclude
            and layout.get("profile_frame_sku_id") != current.profile_frame_sku_id
        ):
            member_profile_payload["profile_frame_sku_id"] = layout.get("profile_frame_sku_id")
        theme = list(layout["theme_colors"]) if layout.get("theme_colors") else None
        if "theme_colors" not in exclude and theme != current.theme_colors:
            if theme is None:
                member_profile_payload["theme_colors"] = None
            elif len(theme) == 2:
                member_profile_payload["theme_colors"] = theme
        if member_profile_payload:
            try:
                await self._patch_member_profile(guild_id, member_profile_payload)
            except DiscordHTTPError as exc:
                if rejected := _to_rejected_fields(exc):
                    raise ApplyRejectedError(rejected) from exc
                raise

    async def edit_member_profile(self, guild_id: str, changes: Mapping[str, Any]) -> None:
        """Change only the given fields of one server's profile."""
        payload: dict[str, Any] = {}
        profile_payload: dict[str, Any] = {}
        for key in ("bio", "pronouns"):
            if key in changes:
                payload[key] = changes[key] or ""
        if "nick" in changes:
            payload["nick"] = changes["nick"] or None
        for key in ("avatar", "banner"):
            if key in changes:
                payload[key] = image_data_uri(changes[key]) if changes[key] else None
        if "avatar_decoration_sku_id" in changes:
            sku = changes["avatar_decoration_sku_id"]
            payload["avatar_decoration_id"] = payload["avatar_decoration_sku_id"] = sku
        if "nameplate_sku_id" in changes:
            payload["collectibles"] = {"nameplate": {"sku_id": changes["nameplate_sku_id"]}}
        for key in ("display_name_font_id", "display_name_effect_id"):
            if key in changes:
                payload[key] = changes[key]
        if "display_name_colors" in changes:
            payload["display_name_colors"] = list(changes["display_name_colors"] or []) or None
        if "accent_color" in changes:
            accent = changes["accent_color"]
            profile_payload["accent_color"] = parse_color(accent) if accent else None
        if "theme_colors" in changes:
            theme = changes["theme_colors"]
            if theme is None:
                profile_payload["theme_colors"] = None
            elif len(theme) == 2:
                profile_payload["theme_colors"] = list(theme)
        if "profile_effect_id" in changes:
            profile_payload["profile_effect_id"] = changes["profile_effect_id"]
        if "profile_frame_sku_id" in changes:
            profile_payload["profile_frame_sku_id"] = changes["profile_frame_sku_id"]
        if payload:
            await self._patch_member(guild_id, payload)
        if profile_payload:
            await self._patch_member_profile(guild_id, profile_payload)
