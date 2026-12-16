import base64
import logging
import os
import re
import tomllib
from pathlib import Path
from typing import Any
from urllib.parse import quote

import msgspec

BASE_DIR = Path(__file__).resolve().parents[3]
CONFIG_PATH = BASE_DIR / "app.toml"

PROD_COOKIE_NAME = "__Host-session"
DEV_COOKIE_NAME = "session-dev"
KEY_PLACEHOLDER = "base64-encoded-32-bytes"
KEY_BYTES = 32

logger = logging.getLogger(__name__)


class ConfigError(RuntimeError):
    """app.toml is missing or invalid."""


class Settings(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """Base for every app.toml section. Unknown keys are typos, so they fail."""


class GeneralConfig(Settings, frozen=True, kw_only=True):
    """``[app]``."""

    dev_mode: bool = False
    # Optional mount prefix when served behind a reverse proxy (e.g. "/discordprofiles").
    base_path: str = ""

    def __post_init__(self) -> None:
        if self.base_path and (
            not self.base_path.startswith("/")
            or self.base_path.startswith("//")
            or self.base_path.endswith("/")
            or any(ord(ch) < 0x20 for ch in self.base_path)
        ):
            raise ValueError('app.base_path must be empty or a clean prefix like "/discordprofiles"')


class DatabaseConfig(Settings, frozen=True, kw_only=True):
    """``[database]``: where PostgreSQL is."""

    host: str
    port: int = 5432
    name: str
    user: str
    password: str
    # "prefer" is fine over a trusted private link; "require" once TLS is set up.
    sslmode: str = "prefer"

    @property
    def dsn(self) -> str:
        """A ``postgresql://`` URL, with the credentials escaped."""
        return f"postgresql://{quote(self.user)}:{quote(self.password)}@{self.host}:{self.port}/{quote(self.name)}"

    @property
    def url(self) -> str:
        """The SQLAlchemy URL, using the asyncpg driver."""
        return self.dsn.replace("postgresql://", "postgresql+asyncpg://", 1)


class OAuthConfig(Settings, frozen=True, kw_only=True):
    """``[discord_oauth]``: the Discord application used for sign-in."""

    client_id: str
    client_secret: str
    redirect_uri: str
    scopes: tuple[str, ...] = ("identify", "guilds")


class SessionConfig(Settings, frozen=True, kw_only=True):
    """``[session]``: the session cookie and its lifetime."""

    cookie_name: str = DEV_COOKIE_NAME
    secure: bool = False
    max_age_seconds: int = 30 * 24 * 3600
    # How often (at most) a session's last_used_at is written back to the DB.
    last_used_throttle_seconds: int = 15 * 60
    oauth_state_ttl_seconds: int = 10 * 60
    # Fixed local destination after a successful login (never user-supplied).
    post_login_redirect: str = "/"

    def __post_init__(self) -> None:
        path = self.post_login_redirect
        if not path.startswith("/") or path.startswith("//") or any(ord(ch) < 0x20 for ch in path):
            raise ValueError("session.post_login_redirect must be a safe local path")


class RateLimitConfig(Settings, frozen=True, kw_only=True):
    """Requests allowed per window, per client address, per endpoint bucket."""

    login_limit: int = 10
    login_window_seconds: int = 60
    callback_limit: int = 10
    callback_window_seconds: int = 60
    token_submit_limit: int = 5
    token_submit_window_seconds: int = 300
    account_delete_limit: int = 3
    account_delete_window_seconds: int = 3600
    profile_apply_limit: int = 10
    profile_apply_window_seconds: int = 60
    profile_write_limit: int = 30
    profile_write_window_seconds: int = 60
    analytics_limit: int = 60
    analytics_window_seconds: int = 60


class LimitsConfig(Settings, frozen=True, kw_only=True):
    """Caps on saved snapshots per user. 0 disables a cap."""

    max_global_profiles: int = 25
    max_guild_profiles_per_guild: int = 10
    max_total_profiles: int = 100


class SecurityConfig(Settings, frozen=True, kw_only=True):
    """``[security]``: token encryption, allowed origins and feature switches."""

    user_token_encryption_key: bytes
    user_token_encryption_key_version: int = 1
    allowed_origins: tuple[str, ...]
    enable_user_token_operations: bool = False
    enable_api_console: bool = False
    token_min_length: int = 40
    token_max_length: int = 300
    max_token_body_bytes: int = 4096
    max_request_body_bytes: int = 32 * 1024 * 1024

    def __post_init__(self) -> None:
        if len(self.user_token_encryption_key) != KEY_BYTES:
            raise ValueError("security.user_token_encryption_key must decode to exactly 32 bytes")
        if not self.allowed_origins:
            raise ValueError("security.allowed_origins must list at least one origin")


class DiscordConfig(Settings, frozen=True, kw_only=True):
    """How the app talks to Discord's REST API with users' own tokens."""

    request_timeout_seconds: float = 15.0
    # A 429 asking us to wait at most this long is retried once; anything
    # longer is reported to the user instead of stalling their request.
    max_rate_limit_wait_seconds: float = 3.0
    guild_cache_ttl_seconds: int = 300
    profile_options_cache_ttl_seconds: int = 60
    # Forget a user's decrypted token and cached Discord data after this much
    # inactivity. It is loaded again on their next request that needs it.
    account_idle_timeout_seconds: int = 900


class AnalyticsConfig(Settings, frozen=True, kw_only=True):
    """``[analytics]``: first-party events and visit summaries."""

    enabled: bool = True
    raw_event_retention_days: int = 395
    admin_discord_user_ids: tuple[str, ...] = ()
    visit_webhook_url: str | None = None
    visit_webhook_interval_seconds: float = 300.0
    visit_webhook_timeout_seconds: float = 10.0

    def __post_init__(self) -> None:
        if self.visit_webhook_interval_seconds <= 0 or self.visit_webhook_timeout_seconds <= 0:
            raise ValueError("Visit webhook interval and timeout must be positive.")
        if self.visit_webhook_url:
            from urllib.parse import urlsplit

            url = urlsplit(self.visit_webhook_url)
            if (url.scheme != "https" or url.netloc != "discord.com" or not url.path.startswith("/api/webhooks/")
                or url.query or url.fragment):
                raise ValueError("Visit webhook URL must be a Discord webhook URL.")


class AppConfig(Settings, frozen=True, kw_only=True):
    """All of app.toml."""

    app: GeneralConfig = GeneralConfig()
    database: DatabaseConfig
    oauth: OAuthConfig = msgspec.field(name="discord_oauth")
    session: SessionConfig = SessionConfig()
    security: SecurityConfig
    discord: DiscordConfig = DiscordConfig()
    rate_limits: RateLimitConfig = RateLimitConfig()
    analytics: AnalyticsConfig = AnalyticsConfig()
    limits: LimitsConfig = LimitsConfig()

    def __post_init__(self) -> None:
        # __Host- cookies are only valid with Secure, Path=/ and no Domain;
        # refuse silently weakened production settings.
        if not self.app.dev_mode and (self.session.cookie_name != PROD_COOKIE_NAME or not self.session.secure):
            raise ValueError(
                "In production (dev_mode = false) the session cookie must be "
                f"named {PROD_COOKIE_NAME!r} with secure = true."
            )

    @property
    def dev_mode(self) -> bool:
        """Whether ``[app] dev_mode`` is on."""
        return self.app.dev_mode


def _store_new_key(path: Path) -> str:
    """Generate an AES-256 key and write it into app.toml.

    It has to be saved: a key that only lived in memory would make every
    stored token unreadable after a restart.
    """
    key = base64.b64encode(os.urandom(KEY_BYTES)).decode()
    text = path.read_text(encoding="utf-8")
    line = f'user_token_encryption_key = "{key}"'
    existing = re.compile(r'^user_token_encryption_key\s*=\s*"[^"]*"\s*$', re.MULTILINE)
    section = re.compile(r"^\[security\]\s*$", re.MULTILINE)
    if existing.search(text):
        text = existing.sub(line, text, count=1)
    elif section.search(text):
        text = section.sub(f"[security]\n{line}", text, count=1)
    else:
        text = text.rstrip("\n") + f"\n\n[security]\n{line}\n"
    path.write_text(text, encoding="utf-8")
    logger.warning("Generated a new user_token_encryption_key and saved it to app.toml.")
    return key


def load_config(path: Path = CONFIG_PATH) -> AppConfig:
    """Read and validate app.toml.

    A missing encryption key is generated and written back to the file.
    Cookie settings default from ``dev_mode``.

    Raises
    ------
    ConfigError
        If the file is missing or a value is invalid.
    """
    if not path.exists():
        raise ConfigError(f"{path.name} not found. Copy app.toml.example to app.toml and fill it in.")
    raw: dict[str, Any] = tomllib.loads(path.read_text(encoding="utf-8"))

    security = raw.setdefault("security", {})
    if security.get("user_token_encryption_key", KEY_PLACEHOLDER) in ("", KEY_PLACEHOLDER):
        security["user_token_encryption_key"] = _store_new_key(path)
    security["allowed_origins"] = [str(origin).rstrip("/") for origin in security.get("allowed_origins", [])]

    dev_mode = bool(raw.get("app", {}).get("dev_mode", False))
    session = raw.setdefault("session", {})
    session.setdefault("cookie_name", DEV_COOKIE_NAME if dev_mode else PROD_COOKIE_NAME)
    session.setdefault("secure", not dev_mode)

    try:
        return msgspec.convert(raw, AppConfig)
    except msgspec.ValidationError as exc:
        raise ConfigError(f"app.toml: {exc}") from exc
