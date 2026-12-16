import msgspec

from app.config import AnalyticsConfig
from tests.conftest import do_login, make_config, running_app


async def test_admin_analytics_returns_aggregates_without_account_details() -> None:
    config = msgspec.structs.replace(make_config(), analytics=AnalyticsConfig(admin_discord_user_ids=("111",)))
    async with running_app(config) as client:
        await do_login(client, discord_user_id=222, username="private-analytics-test-user")
        await do_login(client, discord_user_id=111)

        response = await client.get("/api/admin/analytics?days=7")
        assert response.status_code == 200
        metrics = response.json()
        assert metrics["total_users"] == 2
        assert metrics["new_users"] == 2
        assert len(metrics["daily"]) == 7
        assert {"name": "user_registered", "count": 2} in metrics["event_counts"]
        assert "recent_users" not in metrics
        assert "private-analytics-test-user" not in response.text
