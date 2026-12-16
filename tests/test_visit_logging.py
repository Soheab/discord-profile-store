from unittest.mock import AsyncMock, MagicMock

from app.domain.analytics.visits import VisitLogger


def test_records_only_broad_categories() -> None:
    logger = VisitLogger("configured", 300, 10)
    logger.record("")
    logger.record("profiles/secret-id")
    logger.record("unexpected/secret-id")
    assert logger.counts == {"home": 1, "profiles": 1, "other": 1}
    disabled = VisitLogger(None, 300, 10)
    disabled.record("profiles")
    assert not disabled.counts


async def test_summary_sends_counts_without_identifiers() -> None:
    logger = VisitLogger("configured", 300, 10)
    logger.record("servers/private-id")
    response = MagicMock(status=204)
    context = MagicMock()
    context.__aenter__ = AsyncMock(return_value=response)
    context.__aexit__ = AsyncMock(return_value=False)
    session = MagicMock()
    session.post.return_value = context
    await logger.flush(session)
    payload = session.post.call_args.kwargs["json"]
    assert "servers: 1" in payload["content"]
    assert "private-id" not in payload["content"]
    assert not logger.counts
