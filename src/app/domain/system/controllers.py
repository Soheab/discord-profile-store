from binascii import crc32
from functools import cache
from pathlib import Path
from typing import Final

import msgspec
from curl_cffi.requests import AsyncSession, RequestsError
from litestar import Controller, Request, get
from litestar.exceptions import NotFoundException
from litestar.response import Response

from app.domain.accounts.schemas import Me
from app.domain.sharing.services import SHARE_GROUPS, ShareGroup
from app.lib.discord.enums import (
    DEPRECATED_FONTS,
    DISPLAY_EFFECT_LABELS,
    DISPLAY_FONT_LABELS,
    MAX_DISPLAY_NAME_COLORS,
    TYPING_ANIMATION_LABELS,
    TYPING_INDICATOR_EMOJI_COUNT,
    TYPING_SUGGESTION_LABELS,
    BadgeId,
    NameplatePalette,
    effect_max_colors,
)
lazy from app.config import AppConfig
lazy from app.db.models import TokenStatus, User
lazy from app.domain.accounts.services import UserTokenService
lazy from app.domain.legal.services import LegalService
lazy from app.domain.profiles.services import ProfileService
lazy from app.lib.discord import DiscordAccount

SPA_INDEX: Final = Path(__file__).resolve().parents[2] / "static" / "app" / "index.html"
SERVER_PREFIXES: Final = ("api/", "auth/", "static/", "schema")
"""Paths the browser app never owns, so they 404 instead of getting the app shell."""

CDN_HOSTS: Final = "https://cdn.discordapp.com https://media.discordapp.net"
CONTENT_SECURITY_POLICY: Final = "; ".join(
    (
        "default-src 'self'",
        "script-src 'self'",
        # discord-mana sets inline styles (colours, sizes) on its components.
        "style-src 'self' 'unsafe-inline'",
        f"img-src 'self' data: blob: {CDN_HOSTS}",
        f"media-src 'self' {CDN_HOSTS}",
        "font-src 'self' data:",
        "connect-src 'self'",
        "frame-ancestors 'none'",
        "base-uri 'none'",
        "form-action 'self' https://discord.com",
        "object-src 'none'",
    )
)


class Features(msgspec.Struct, frozen=True, kw_only=True):
    """Switches the browser app needs to know about."""

    api_console: bool
    token_operations: bool
    admin: bool


class SessionState(msgspec.Struct, frozen=True, kw_only=True):
    """``GET /api/session``: who's signed in and what they can do."""

    user: Me | None
    legal_accepted: bool
    discord_connected: bool
    """A stored token works, so live profile features are available."""
    token_status: TokenStatus | None
    profile_count: int
    features: Features


class Option(msgspec.Struct, frozen=True, kw_only=True, omit_defaults=True):
    """One choice in a picker."""

    id: int
    label: str
    deprecated: bool = False
    max_colors: int | None = None


class Catalog(msgspec.Struct, frozen=True, kw_only=True):
    """``GET /api/catalog``: fixed choices and limits, for pickers and validation."""

    fonts: list[Option]
    effects: list[Option]
    typing_animations: list[Option]
    typing_suggestions: list[Option]
    typing_emoji_count: int
    max_display_name_colors: int
    nameplate_palettes: list[str]
    badges: list[Option]
    """Known badge ids, to name them on snapshots; live names come from Discord."""
    share_groups: tuple[ShareGroup, ...]
    max_global_profiles: int
    max_guild_profiles_per_guild: int
    max_total_profiles: int


@cache
def _read_index_html(_mtime_ns: int, _size: int) -> bytes:
    return SPA_INDEX.read_bytes()


def _index_html() -> bytes:
    try:
        stat = SPA_INDEX.stat()
        return _read_index_html(stat.st_mtime_ns, stat.st_size)
    except FileNotFoundError:
        return b"<!doctype html><title>Profile Store</title><p>The front end isn't built. Run <code>npm run build</code> in frontend/."


def _loop_decoration(data: bytes) -> bytes:
    """Set an APNG to loop indefinitely and update the animation chunk checksum."""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return data
    offset = 8
    while offset + 12 <= len(data):
        size = int.from_bytes(data[offset : offset + 4], "big")
        end = offset + size + 12
        if end > len(data):
            break
        chunk = data[offset + 4 : offset + 8]
        if chunk == b"acTL" and size == 8:
            if data[offset + 12 : offset + 16] == bytes(4):
                return data
            animation = data[offset + 4 : offset + 12] + bytes(4)
            return data[: offset + 4] + animation + crc32(animation).to_bytes(4, "big") + data[end:]
        if chunk == b"IDAT":
            break
        offset = end
    return data


class SystemController(Controller):
    """Session state, the picker catalog, and the browser app's shell."""

    @get("/api/preview/decoration/{sku:int}", include_in_schema=False)
    async def preview_decoration(self, sku: int) -> Response[bytes]:
        """Serve the shop's animated decoration as a continuously looping APNG."""
        if not 0 < sku < 2**64:
            raise NotFoundException()
        try:
            async with AsyncSession() as session:
                asset = await session.get(
                    f"https://cdn.discordapp.com/media/v1/collectibles-shop/{sku}/animated",
                    timeout=8,
                    allow_redirects=False,
                )
        except RequestsError as exc:
            raise NotFoundException() from exc
        if asset.status_code != 200 or not asset.content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise NotFoundException()
        return Response(
            _loop_decoration(asset.content), media_type="image/png", headers={"Cache-Control": "public, max-age=86400"}
        )

    @get("/api/session")
    async def session(
        self,
        config: AppConfig,
        auth_user: User | None,
        account: DiscordAccount | None,
        tokens: UserTokenService,
        legal: LegalService,
        profiles: ProfileService,
    ) -> SessionState:
        """Describe the signed-in user, or say nobody is."""
        features = Features(
            api_console=config.security.enable_api_console,
            token_operations=tokens.enabled,
            admin=auth_user is not None and auth_user.discord_id in config.analytics.admin_discord_user_ids,
        )
        if auth_user is None:
            return SessionState(
                user=None,
                legal_accepted=False,
                discord_connected=False,
                token_status=None,
                profile_count=0,
                features=features,
            )
        status = await tokens.get_status(auth_user.id)
        return SessionState(
            user=Me.build(auth_user, token_configured=status.configured),
            legal_accepted=await legal.has_accepted_current(auth_user.id),
            discord_connected=account is not None,
            token_status=status.validation_status,
            profile_count=await profiles.count_for(auth_user.id),
            features=features,
        )

    @get("/api/catalog", cache=3600)
    async def catalog(self, config: AppConfig) -> Catalog:
        """List fonts, effects, typing styles and limits.

        Deprecated fonts are listed (old snapshots use them) but flagged, so
        pickers can leave them out.
        """
        return Catalog(
            fonts=[
                Option(id=font.value, label=text, deprecated=font in DEPRECATED_FONTS)
                for font, text in DISPLAY_FONT_LABELS.items()
            ],
            effects=[
                Option(id=effect.value, label=text, max_colors=effect_max_colors(effect.value))
                for effect, text in DISPLAY_EFFECT_LABELS.items()
            ],
            typing_animations=[Option(id=v.value, label=text) for v, text in TYPING_ANIMATION_LABELS.items()],
            typing_suggestions=[Option(id=v.value, label=text) for v, text in TYPING_SUGGESTION_LABELS.items()],
            typing_emoji_count=TYPING_INDICATOR_EMOJI_COUNT,
            max_display_name_colors=MAX_DISPLAY_NAME_COLORS,
            nameplate_palettes=[palette.value for palette in NameplatePalette],
            badges=[Option(id=b.value, label=b.name.replace("_", " ").title()) for b in BadgeId],
            share_groups=SHARE_GROUPS,
            max_global_profiles=config.limits.max_global_profiles,
            max_guild_profiles_per_guild=config.limits.max_guild_profiles_per_guild,
            max_total_profiles=config.limits.max_total_profiles,
        )

    @get(["/", "/{path:path}"], include_in_schema=False)
    async def app_shell(self, request: Request, path: str = "") -> Response[bytes]:
        """Serve the browser app for any page; it does its own routing."""
        if path.lstrip("/").startswith(SERVER_PREFIXES):
            raise NotFoundException
        request.app.state.visit_logger.record(path)
        return Response(
            _index_html(),
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-cache", "Content-Security-Policy": CONTENT_SECURITY_POLICY},
        )
