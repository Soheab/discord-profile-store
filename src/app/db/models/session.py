lazy from datetime import datetime

from advanced_alchemy.base import BigIntAuditBase
from advanced_alchemy.types import DateTimeUTC
from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

lazy from app.db.models.user import User


class UserSession(BigIntAuditBase):
    """An opaque browser session.

    Only the SHA-256 of the raw token is stored; logging out deletes the row.
    """

    __tablename__ = "user_sessions"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTimeUTC(timezone=True), index=True)
    last_used_at: Mapped[datetime] = mapped_column(DateTimeUTC(timezone=True))

    # Every authenticated request needs the user, so load it in the same query.
    user: Mapped[User] = relationship(lazy="joined", innerjoin=True)
