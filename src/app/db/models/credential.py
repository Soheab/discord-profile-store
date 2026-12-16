from enum import StrEnum
lazy from datetime import datetime

from advanced_alchemy.base import BigIntAuditBase
from advanced_alchemy.types import DateTimeUTC
from sqlalchemy import Enum, ForeignKey, LargeBinary, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column


class TokenStatus(StrEnum):
    """What happened the last time a stored token was used."""

    UNKNOWN = "unknown"
    VALID = "valid"
    INVALID = "invalid"
    UNDECRYPTABLE = "undecryptable"


class DiscordCredential(BigIntAuditBase):
    """The one Discord token a user may store, AES-256-GCM encrypted.

    The plaintext is never stored.
    """

    __tablename__ = "discord_credentials"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    encrypted_token: Mapped[bytes] = mapped_column(LargeBinary)
    nonce: Mapped[bytes] = mapped_column(LargeBinary)
    key_version: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[TokenStatus] = mapped_column(
        Enum(TokenStatus, native_enum=False, length=16, validate_strings=True),
        default=TokenStatus.UNKNOWN,
    )
    validated_at: Mapped[datetime | None] = mapped_column(DateTimeUTC(timezone=True))
