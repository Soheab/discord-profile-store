import msgspec
from litestar import Controller, get, post
from litestar.exceptions import ClientException

from app.db.models import LegalDocument, User
from app.domain.auth.guards import require_user
from app.domain.legal.constants import LEGAL, PRIVACY_VERSION, TERMS_VERSION
lazy from app.domain.legal.services import LegalService


class LegalInfo(msgspec.Struct, frozen=True, kw_only=True):
    """Who runs the site and which document versions are current."""

    operator: str
    contact: str
    address: str
    effective_date: str
    last_updated: str
    terms_version: str
    privacy_version: str


class AcceptInput(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """``POST /api/legal/accept``."""

    accept: bool


class LegalController(Controller):
    """The legal documents' details, and accepting them after sign-in."""

    path = "/api/legal"

    @get()
    async def info(self) -> LegalInfo:
        """Return the operator details and current document versions."""
        return LegalInfo(**LEGAL, terms_version=TERMS_VERSION, privacy_version=PRIVACY_VERSION)

    @post("/accept", guards=(require_user,), status_code=204)
    async def accept(self, data: AcceptInput, auth_user: User, legal: LegalService) -> None:
        """Record acceptance of the current Terms and privacy policy."""
        if not data.accept:
            raise ClientException(detail="Accept the Terms and privacy policy to continue.")
        await legal.accept(auth_user.id, LegalDocument.TERMS, LegalDocument.PRIVACY)
