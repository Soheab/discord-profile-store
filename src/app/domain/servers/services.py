from typing import Any
lazy from collections.abc import Iterable

from advanced_alchemy.repository import SQLAlchemyAsyncRepository
from advanced_alchemy.service import SQLAlchemyAsyncRepositoryService
from sqlalchemy import delete

from app.db.models import UserGuild


class UserGuildService(SQLAlchemyAsyncRepositoryService[UserGuild]):
    """The server lists saved at OAuth2 login."""

    class Repo(SQLAlchemyAsyncRepository[UserGuild]):
        model_type = UserGuild

    repository_type = Repo

    async def replace_for(self, user_id: int, guilds: Iterable[dict[str, Any]]) -> None:
        """Swap the cached guild list for a fresh one from OAuth2."""
        await self.repository.session.execute(delete(UserGuild).where(UserGuild.user_id == user_id))
        unique = {str(guild["id"]): guild for guild in guilds}
        if unique:
            await self.create_many(
                [
                    UserGuild(
                        user_id=user_id,
                        guild_id=guild_id,
                        name=guild["name"],
                        icon_hash=guild.get("icon_hash"),
                    )
                    for guild_id, guild in unique.items()
                ]
            )

    async def list_for(self, user_id: int) -> list[UserGuild]:
        """List the user's saved servers by name."""
        guilds = await self.list(UserGuild.user_id == user_id)
        return sorted(guilds, key=lambda guild: guild.name.casefold())
