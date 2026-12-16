from advanced_alchemy.base import BigIntAuditBase
from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


class UserGuild(BigIntAuditBase):
    """A server the user is in, from the OAuth2 ``guilds`` scope.

    Refreshed at every login, so server lists don't need the user token.
    """

    __tablename__ = "user_guilds"
    __table_args__ = (UniqueConstraint("user_id", "guild_id"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    guild_id: Mapped[str] = mapped_column(String(20))
    name: Mapped[str] = mapped_column(String(100))
    icon_hash: Mapped[str | None] = mapped_column(String(64))

    @property
    def icon_url(self) -> str | None:
        """The server icon."""
        if not self.icon_hash:
            return None
        return f"https://cdn.discordapp.com/icons/{self.guild_id}/{self.icon_hash}.png"
