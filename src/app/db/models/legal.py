from enum import StrEnum
lazy from datetime import datetime

from advanced_alchemy.base import BigIntAuditBase
from advanced_alchemy.types import DateTimeUTC
from sqlalchemy import Enum, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column


class LegalDocument(StrEnum):
    """A document users accept a version of."""

    TERMS = "terms"
    PRIVACY = "privacy"
    TOKEN_DISCLOSURE = "token_disclosure"  # noqa: S105 - a document name, not a secret


class LegalAcceptance(BigIntAuditBase):
    """Which version of each legal document a user last accepted."""

    __tablename__ = "legal_acceptances"
    __table_args__ = (UniqueConstraint("user_id", "document"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    document: Mapped[LegalDocument] = mapped_column(
        Enum(LegalDocument, native_enum=False, length=32, validate_strings=True)
    )
    version: Mapped[str] = mapped_column(String(32))
    accepted_at: Mapped[datetime] = mapped_column(DateTimeUTC(timezone=True))
