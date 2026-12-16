import hashlib
import hmac
from datetime import UTC, datetime, timedelta
from typing import Final

import msgspec
from advanced_alchemy.repository import SQLAlchemyAsyncRepository
from advanced_alchemy.service import SQLAlchemyAsyncRepositoryService
from sqlalchemy import delete, distinct, func, select
from sqlalchemy.dialects.postgresql import insert

from app.db.models import (
    AnalyticsEvent,
    DiscordCredential,
    GuildProfile,
    Profile,
    TokenStatus,
    User,
    UserSession,
)
from app.domain.analytics.exceptions import AnalyticsError
lazy from app.config import AnalyticsConfig

type PropertyValue = str | int | bool

# Every event the app may record, with the only properties it may carry.
EVENT_PROPERTIES: Final[dict[str, frozenset[str]]] = {
    "user_registered": frozenset(),
    "user_logged_in": frozenset(),
    "user_logged_out": frozenset(),
    "snapshot_created": frozenset({"snapshot_type"}),
    "snapshot_updated": frozenset({"snapshot_type"}),
    "snapshot_deleted": frozenset({"snapshot_type"}),
    "snapshot_imported": frozenset(),
    "snapshot_exported": frozenset(),
    "snapshot_applied": frozenset({"snapshot_type", "result", "failure_category", "guild_reference"}),
    "global_snapshot_created": frozenset(),
    "server_snapshot_created": frozenset({"guild_reference"}),
    "editor_opened": frozenset(),
    "editor_saved": frozenset({"editor_feature"}),
    "editor_cancelled": frozenset(),
    "user_token_configured": frozenset(),
    "user_token_replaced": frozenset(),
    "user_token_removed": frozenset(),
    "profile_apply_failed": frozenset({"snapshot_type", "failure_category"}),
    "account_export_requested": frozenset(),
    "account_deleted": frozenset(),
}
# Events that count a user as "meaningfully active".
MEANINGFUL_EVENTS: Final = (
    "snapshot_created",
    "snapshot_updated",
    "snapshot_applied",
    "snapshot_imported",
    "snapshot_exported",
    "editor_saved",
)
SNAPSHOT_EVENTS: Final = (
    "snapshot_created",
    "global_snapshot_created",
    "server_snapshot_created",
)
MAX_DASHBOARD_DAYS: Final = 395


class DailyMetric(msgspec.Struct, frozen=True, kw_only=True):
    """One UTC calendar day in the dashboard time series."""

    date: str
    new_users: int
    active_users: int
    snapshots: int
    applies: int


class EventCount(msgspec.Struct, frozen=True, kw_only=True):
    """Count of one event type within the selected window."""

    name: str
    count: int


class DashboardMetrics(msgspec.Struct, frozen=True, kw_only=True):
    """Aggregate numbers and time series for the admin page."""

    days: int
    total_users: int
    new_users: int
    active_users: int
    users_with_token: int
    valid_tokens: int
    active_sessions: int
    first_snapshot_users: int
    second_snapshot_users: int
    global_snapshots: int
    server_snapshots: int
    stored_global_snapshots: int
    stored_server_snapshots: int
    storage_bytes: int
    applies: int
    apply_failures: int
    daily: list[DailyMetric]
    event_counts: list[EventCount]


class AnalyticsService(SQLAlchemyAsyncRepositoryService[AnalyticsEvent]):
    """Records allowlisted product events and reads back aggregates."""

    class Repo(SQLAlchemyAsyncRepository[AnalyticsEvent]):
        model_type = AnalyticsEvent

    repository_type = Repo

    async def record(
        self,
        config: AnalyticsConfig,
        user_id: int | None,
        name: str,
        properties: dict[str, PropertyValue] | None = None,
        *,
        idempotency_key: str | None = None,
    ) -> None:
        """Store one event, if analytics is enabled.

        Parameters
        ----------
        config : AnalyticsConfig
            The ``[analytics]`` settings.
        user_id : int or None
            The local user the event belongs to.
        name : str
            A key of ``EVENT_PROPERTIES``.
        properties : dict, optional
            Simple values, restricted to the properties allowed for ``name``.
        idempotency_key : str, optional
            When set, recording the same key again is a no-op.

        Raises
        ------
        AnalyticsError
            If the event or one of its properties isn't on the allowlist.
        """
        if not config.enabled:
            return
        allowed = EVENT_PROPERTIES.get(name)
        properties = properties or {}
        if allowed is None or not properties.keys() <= allowed:
            raise AnalyticsError("Unknown analytics event or property.")
        if not all(isinstance(value, str | int | bool) for value in properties.values()):
            raise AnalyticsError("Analytics properties must be plain strings, ints or bools.")
        statement = insert(AnalyticsEvent).values(
            user_id=user_id,
            name=name,
            version=1,
            properties=properties,
            occurred_at=datetime.now(UTC),
            idempotency_key=idempotency_key,
        )
        await self.repository.session.execute(
            statement.on_conflict_do_nothing(index_elements=[AnalyticsEvent.idempotency_key])
        )

    async def delete_expired(self, config: AnalyticsConfig) -> None:
        """Drop raw events older than ``raw_event_retention_days``."""
        cutoff = datetime.now(UTC) - timedelta(days=config.raw_event_retention_days)
        await self.repository.session.execute(delete(AnalyticsEvent).where(AnalyticsEvent.occurred_at < cutoff))

    async def dashboard(self, days: int) -> DashboardMetrics:
        """Aggregate the last ``days`` days (clamped to 1-395)."""
        days = max(1, min(days, MAX_DASHBOARD_DAYS))
        now = datetime.now(UTC)
        since = now - timedelta(days=days)
        session = self.repository.session
        event = AnalyticsEvent
        recent = event.occurred_at >= since

        users = (
            await session.execute(
                select(
                    func.count(),
                    func.count().filter(User.created_at >= since),
                ).select_from(User)
            )
        ).one()
        events = (
            await session.execute(
                select(
                    func.count(distinct(event.user_id)).filter(recent, event.name.in_(MEANINGFUL_EVENTS)),
                    func.count(distinct(event.user_id)).filter(event.name.in_(SNAPSHOT_EVENTS)),
                    func.count().filter(
                        recent,
                        event.name.in_(("snapshot_created", "global_snapshot_created")),
                    ),
                    func.count().filter(recent, event.name == "server_snapshot_created"),
                    func.count().filter(recent, event.name == "snapshot_applied"),
                    func.count().filter(recent, event.name == "profile_apply_failed"),
                )
            )
        ).one()
        repeat_snapshotters = await session.scalar(
            select(func.count()).select_from(
                select(event.user_id)
                .where(event.name == "snapshot_created")
                .group_by(event.user_id)
                .having(func.count() >= 2)
                .subquery()
            )
        )

        token_stats = (
            await session.execute(
                select(
                    func.count(),
                    func.count().filter(DiscordCredential.status == TokenStatus.VALID),
                ).select_from(DiscordCredential)
            )
        ).one()
        active_sessions = (
            await session.scalar(
                select(func.count()).select_from(UserSession).where(UserSession.expires_at > now)
            )
            or 0
        )

        global_storage = (
            await session.execute(
                select(
                    func.count(),
                    func.coalesce(
                        func.sum(
                            func.coalesce(func.octet_length(Profile.avatar), 0)
                            + func.coalesce(func.octet_length(Profile.banner), 0)
                            + func.coalesce(func.octet_length(Profile.avatar_decoration), 0)
                        ),
                        0,
                    ),
                ).select_from(Profile)
            )
        ).one()
        server_storage = (
            await session.execute(
                select(
                    func.count(),
                    func.coalesce(
                        func.sum(
                            func.coalesce(func.octet_length(GuildProfile.avatar), 0)
                            + func.coalesce(func.octet_length(GuildProfile.banner), 0)
                        ),
                        0,
                    ),
                ).select_from(GuildProfile)
            )
        ).one()

        # Daily time series (zero-filled across the full window).
        start_day = (now - timedelta(days=days - 1)).replace(hour=0, minute=0, second=0, microsecond=0)
        user_day = func.date_trunc("day", User.created_at).label("day")
        daily_new_users = {
            row.day.date().isoformat(): row.count
            for row in (
                await session.execute(
                    select(user_day, func.count().label("count"))
                    .where(User.created_at >= start_day)
                    .group_by(user_day)
                )
            )
        }
        event_day = func.date_trunc("day", event.occurred_at).label("day")
        daily_events = {
            row.day.date().isoformat(): (row.active_users, row.snapshots, row.applies)
            for row in (
                await session.execute(
                    select(
                        event_day,
                        func.count(distinct(event.user_id))
                        .filter(event.name.in_((*MEANINGFUL_EVENTS, "user_logged_in")))
                        .label("active_users"),
                        func.count().filter(event.name.in_(SNAPSHOT_EVENTS)).label("snapshots"),
                        func.count().filter(event.name == "snapshot_applied").label("applies"),
                    )
                    .where(event.occurred_at >= start_day)
                    .group_by(event_day)
                )
            )
        }
        daily: list[DailyMetric] = []
        for offset in range(days):
            day_str = (start_day + timedelta(days=offset)).date().isoformat()
            active_u, snaps, applies = daily_events.get(day_str, (0, 0, 0))
            daily.append(
                DailyMetric(
                    date=day_str,
                    new_users=daily_new_users.get(day_str, 0),
                    active_users=active_u,
                    snapshots=snaps,
                    applies=applies,
                )
            )

        # Event breakdown within the selected window.
        event_rows = (
            await session.execute(
                select(event.name, func.count().label("count"))
                .where(recent)
                .group_by(event.name)
                .order_by(func.count().desc(), event.name.asc())
            )
        ).all()
        event_counts = [EventCount(name=row.name, count=row.count) for row in event_rows]

        return DashboardMetrics(
            days=days,
            total_users=users[0],
            new_users=users[1],
            active_users=events[0],
            users_with_token=token_stats[0],
            valid_tokens=token_stats[1],
            active_sessions=active_sessions,
            first_snapshot_users=events[1],
            second_snapshot_users=repeat_snapshotters or 0,
            global_snapshots=events[2],
            server_snapshots=events[3],
            stored_global_snapshots=global_storage[0],
            stored_server_snapshots=server_storage[0],
            storage_bytes=int(global_storage[1]) + int(server_storage[1]),
            applies=events[4],
            apply_failures=events[5],
            daily=daily,
            event_counts=event_counts,
        )


def guild_reference(key: bytes, guild_id: str) -> str:
    """Return a keyed hash of a guild id, so events never hold the raw id."""
    return hmac.new(key, guild_id.encode(), hashlib.sha256).hexdigest()
