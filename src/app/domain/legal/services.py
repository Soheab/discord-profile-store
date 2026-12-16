from datetime import UTC, datetime

from advanced_alchemy.repository import SQLAlchemyAsyncRepository
from advanced_alchemy.service import SQLAlchemyAsyncRepositoryService
from sqlalchemy.dialects.postgresql import insert

from app.db.models import LegalAcceptance, LegalDocument
from app.domain.legal.constants import CURRENT_VERSIONS


class LegalService(SQLAlchemyAsyncRepositoryService[LegalAcceptance]):
    """Which versions of the legal documents each user accepted."""

    class Repo(SQLAlchemyAsyncRepository[LegalAcceptance]):
        model_type = LegalAcceptance

    repository_type = Repo

    async def accept(self, user_id: int, *documents: LegalDocument) -> None:
        """Record acceptance of the current version of each document."""
        now = datetime.now(UTC)
        rows = [
            {
                "user_id": user_id,
                "document": document,
                "version": CURRENT_VERSIONS[document],
                "accepted_at": now,
                "created_at": now,
                "updated_at": now,
            }
            for document in documents
        ]
        statement = insert(LegalAcceptance).values(rows)
        await self.repository.session.execute(
            statement.on_conflict_do_update(
                index_elements=[LegalAcceptance.user_id, LegalAcceptance.document],
                set_={
                    "version": statement.excluded.version,
                    "accepted_at": statement.excluded.accepted_at,
                    "updated_at": statement.excluded.updated_at,
                },
            )
        )

    async def has_accepted_current(self, user_id: int) -> bool:
        """Whether the user accepted the current Terms and Privacy Policy."""
        accepted = {
            row.document: row.version
            for row in await self.list(
                LegalAcceptance.user_id == user_id,
                LegalAcceptance.document.in_((LegalDocument.TERMS, LegalDocument.PRIVACY)),
            )
        }
        return all(
            accepted.get(document) == CURRENT_VERSIONS[document]
            for document in (LegalDocument.TERMS, LegalDocument.PRIVACY)
        )
