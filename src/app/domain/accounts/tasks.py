import asyncio
import logging

lazy from app.domain.accounts.services import DiscordAccounts

logger = logging.getLogger(__name__)


async def sweep_idle_accounts(accounts: DiscordAccounts) -> None:
    """Forget Discord accounts nobody has used for a while.

    Runs for the life of the app. Checking four times per timeout keeps an
    idle account around for at most 1.25x the timeout.
    """
    interval = max(60, accounts.config.account_idle_timeout_seconds // 4)
    while True:
        await asyncio.sleep(interval)
        try:
            await accounts.drop_idle()
        except Exception:
            logger.exception("Idle account sweep failed")
