lazy from datetime import datetime

from advanced_alchemy.base import BigIntAuditBase
from advanced_alchemy.types import DateTimeUTC
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

CDN_ROOT = "https://cdn.discordapp.com"
DEFAULT_AVATAR_COUNT = 6


class User(BigIntAuditBase):
    """A local account, created on the first Discord OAuth2 login.

    ``discord_id`` is the stable identity; the name and avatar are refreshed
    at every login and only used for display.
    """

    __tablename__ = "users"

    discord_id: Mapped[str] = mapped_column(String(20), unique=True)
    username: Mapped[str] = mapped_column(String(32))
    global_name: Mapped[str | None] = mapped_column(String(32))
    avatar_hash: Mapped[str | None] = mapped_column(String(64))
    last_login_at: Mapped[datetime | None] = mapped_column(DateTimeUTC(timezone=True))

    @property
    def display_name(self) -> str:
        """The global name, falling back to the username."""
        return self.global_name or self.username

    @property
    def avatar_url(self) -> str:
        """The avatar, or the default avatar Discord would show instead."""
        if self.avatar_hash is None:
            index = (int(self.discord_id) >> 22) % DEFAULT_AVATAR_COUNT
            return f"{CDN_ROOT}/embed/avatars/{index}.png"
        url = f"{CDN_ROOT}/avatars/{self.discord_id}/{self.avatar_hash}.webp?size=1024"
        return f"{url}&animated=true" if self.avatar_hash.startswith("a_") else url
