from typing import Any

from advanced_alchemy.base import BigIntAuditBase
from sqlalchemy import (
    BigInteger,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    false,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column


class ProfileLook:
    """Columns shared by global snapshots and per-server layouts."""

    name: Mapped[str] = mapped_column(String(100))
    is_applied: Mapped[bool] = mapped_column(default=False, server_default=false())
    avatar: Mapped[bytes | None] = mapped_column(LargeBinary)
    banner: Mapped[bytes | None] = mapped_column(LargeBinary)
    bio: Mapped[str | None] = mapped_column(Text)
    pronouns: Mapped[str | None] = mapped_column(String(40))
    nameplate_sku_id: Mapped[str | None] = mapped_column(String(20))
    nameplate_asset: Mapped[str | None] = mapped_column(Text)
    nameplate_label: Mapped[str | None] = mapped_column(Text)
    avatar_decoration_sku_id: Mapped[str | None] = mapped_column(String(20))
    avatar_decoration_asset: Mapped[str | None] = mapped_column(Text)
    display_name_font_id: Mapped[int | None] = mapped_column(Integer)
    display_name_effect_id: Mapped[int | None] = mapped_column(Integer)
    display_name_colors: Mapped[list[int]] = mapped_column(ARRAY(Integer), default=list, server_default="{}")
    accent_color: Mapped[str | None] = mapped_column(String(7))
    theme_colors: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    profile_effect_id: Mapped[str | None] = mapped_column(String(20))
    profile_frame_sku_id: Mapped[str | None] = mapped_column(String(20))


class Profile(ProfileLook, BigIntAuditBase):
    """A saved global profile snapshot."""

    __tablename__ = "profiles"
    __table_args__ = (
        Index(
            "uq_profiles_applied",
            "user_id",
            unique=True,
            postgresql_where=text("is_applied"),
        ),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    username: Mapped[str] = mapped_column(String(32))
    global_name: Mapped[str | None] = mapped_column(String(32))
    avatar_decoration: Mapped[bytes | None] = mapped_column(LargeBinary)
    note: Mapped[str | None] = mapped_column(Text)
    tag_guild_id: Mapped[str | None] = mapped_column(String(20))
    tag_text: Mapped[str | None] = mapped_column(String(8))
    tag_badge_url: Mapped[str | None] = mapped_column(Text)
    nameplate_palette: Mapped[str | None] = mapped_column(String(32))
    nameplate_expires_at: Mapped[int | None] = mapped_column(BigInteger)
    typing_indicator_style: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    badges: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    badge_settings: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    """``{display_order, hidden_badges}``; ``None`` leaves badges alone when applying."""


class GuildProfile(ProfileLook, BigIntAuditBase):
    """A saved per-server (guild member) layout."""

    __tablename__ = "guild_profiles"
    __table_args__ = (
        Index("ix_guild_profiles_user_guild", "user_id", "guild_id"),
        Index(
            "uq_guild_profiles_applied",
            "user_id",
            "guild_id",
            unique=True,
            postgresql_where=text("is_applied"),
        ),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    guild_id: Mapped[str] = mapped_column(String(20))
    nick: Mapped[str | None] = mapped_column(String(32))
