from typing import Any
lazy from datetime import datetime

from advanced_alchemy.base import BigIntBase
from advanced_alchemy.types import DateTimeUTC
from sqlalchemy import ForeignKey, Index, SmallInteger, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column


class AnalyticsEvent(BigIntBase):
    """A first-party product event.

    Properties are allowlisted by the analytics service, so credentials,
    IP addresses and profile content never end up here.
    """

    __tablename__ = "analytics_events"
    __table_args__ = (Index("ix_analytics_events_name_time", "name", "occurred_at"),)

    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    version: Mapped[int] = mapped_column(SmallInteger, default=1)
    properties: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(DateTimeUTC(timezone=True), index=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True)
