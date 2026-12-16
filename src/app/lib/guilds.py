from app.lib.discord import DiscordAccount, DiscordError
from app.lib.discord.types import Guild
lazy from app.domain.servers.services import UserGuildService


async def list_guilds(user_guilds: UserGuildService, user_id: int, account: DiscordAccount | None) -> list[Guild]:
    """List the user's servers, preferring the list saved at OAuth2 login.

    Only falls back to asking Discord with the user token when nothing was
    saved, so listing servers normally costs no Discord requests.
    """
    saved = await user_guilds.list_for(user_id)
    if saved:
        return [Guild(id=row.guild_id, name=row.name, icon_url=row.icon_url) for row in saved]
    if account is None:
        return []
    try:
        return await account.guilds()
    except DiscordError:
        return []
