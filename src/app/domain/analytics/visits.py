"""Small, anonymous page-load summaries for a dedicated Discord webhook."""

import asyncio
import logging
from collections import Counter

import aiohttp

logger = logging.getLogger(__name__)
PAGE_CATEGORIES = frozenset({"current", "profiles", "servers", "account", "demo", "terms", "privacy", "about"})


class VisitLogger:
    """Count page loads in memory and periodically send a summary."""

    def __init__(self, url: str | None, interval: float, timeout: float) -> None:
        self.url = url
        self.interval = interval
        self.timeout = timeout
        self.counts: Counter[str] = Counter()

    def record(self, path: str) -> None:
        """Count a page load without retaining identifiers or arbitrary paths."""
        if not self.url:
            return
        category = path.strip("/").split("/", 1)[0]
        self.counts[category if category in PAGE_CATEGORIES else ("home" if not category else "other")] += 1

    async def run(self) -> None:
        """Send summaries without blocking page requests."""
        if not self.url:
            return
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=self.timeout)) as session:
            while True:
                await asyncio.sleep(self.interval)
                await self.flush(session)

    async def flush(self, session: aiohttp.ClientSession) -> None:
        """Send pending counts once; failures never expose the webhook URL."""
        if not self.url or not self.counts:
            return
        counts = self.counts
        self.counts = Counter()
        lines = [f"{name}: {count}" for name, count in sorted(counts.items())]
        try:
            async with session.post(self.url, json={"content": "**Profile Store page loads**\n" + "\n".join(lines)}, allow_redirects=False) as response:
                if response.status >= 400:
                    logger.warning("Visit webhook returned status %s", response.status)
        except (aiohttp.ClientError, TimeoutError):
            logger.warning("Could not send visit summary to webhook")
