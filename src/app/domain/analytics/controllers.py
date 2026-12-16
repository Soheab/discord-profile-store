from typing import Annotated

from litestar import Controller, get
from litestar.exceptions import PermissionDeniedException
from litestar.params import Parameter

from app.domain.auth.guards import require_user
lazy from app.config import AppConfig
lazy from app.db.models import User
lazy from app.domain.analytics.services import AnalyticsService, DashboardMetrics

DEFAULT_DAYS = 30


class AnalyticsController(Controller):
    """Admin-only product metrics."""

    path = "/api/admin/analytics"
    guards = (require_user,)

    @get()
    async def dashboard(
        self,
        config: AppConfig,
        auth_user: User,
        analytics: AnalyticsService,
        days: Annotated[int, Parameter(ge=1, le=365)] = DEFAULT_DAYS,
    ) -> DashboardMetrics:
        """Return aggregates over the last ``days`` days."""
        if auth_user.discord_id not in config.analytics.admin_discord_user_ids:
            raise PermissionDeniedException(detail="Administrator access required.")
        return await analytics.dashboard(days)
