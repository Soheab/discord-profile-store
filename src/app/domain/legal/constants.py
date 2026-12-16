from app.db.models import LegalDocument

TERMS_VERSION = "2026-12-16.1"
PRIVACY_VERSION = "2026-12-16.2"
TOKEN_DISCLOSURE_VERSION = "2026-07-17.1"  # noqa: S105 - a document version, not a secret

CURRENT_VERSIONS: dict[LegalDocument, str] = {
    LegalDocument.TERMS: TERMS_VERSION,
    LegalDocument.PRIVACY: PRIVACY_VERSION,
    LegalDocument.TOKEN_DISCLOSURE: TOKEN_DISCLOSURE_VERSION,
}

# Owner details shown on the legal pages.
LEGAL = {
    "operator": "Soheab",
    "contact": "soheab@soheab.com",
    "address": "",
    "effective_date": "2026-12-16",
    "last_updated": "2026-12-16",
}
