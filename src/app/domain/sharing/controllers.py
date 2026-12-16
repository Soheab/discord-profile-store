from typing import Annotated, Any

import msgspec
from litestar import Controller, Request, get, post
from litestar.exceptions import ClientException
from litestar.response import Response

from app.domain.auth.guards import require_user
from app.domain.profiles.schemas import SnapshotName, SnapshotView
from app.domain.profiles.services import GuildProfileService, ProfileService, check_global_limit
from app.domain.sharing.services import SHARE_GROUPS, ShareGroup, build_bundle, parse_bundle
from app.lib.rate_limit import check_rate_limit
lazy from app.config import AppConfig
lazy from app.db.models import User
lazy from app.domain.analytics.services import AnalyticsService

MAX_BUNDLE_CHARS = 30 * 1024 * 1024
"""Three base64 images plus text; well past anything a real bundle needs."""


class ShareRequest(msgspec.Struct, frozen=True, forbid_unknown_fields=True):
    """Which parts of the snapshot go in the share file."""

    groups: list[str]


class ImportRequest(msgspec.Struct, frozen=True, kw_only=True, forbid_unknown_fields=True):
    """A share file's text, read by the browser, plus an optional new name."""

    bundle: Annotated[str, msgspec.Meta(max_length=MAX_BUNDLE_CHARS)]
    name: SnapshotName | None = None


class SharingController(Controller):
    """Share files: download a snapshot, import someone else's."""

    path = "/api"
    guards = (require_user,)

    @get("/share-groups")
    async def share_groups(self) -> tuple[ShareGroup, ...]:
        """List the parts of a snapshot that can be shared."""
        return SHARE_GROUPS

    @post("/profiles/{profile_id:int}/share", status_code=200)
    async def download(
        self,
        profile_id: int,
        data: ShareRequest,
        config: AppConfig,
        auth_user: User,
        profiles: ProfileService,
        analytics: AnalyticsService,
    ) -> Response[bytes]:
        """Build the share file for download."""
        profile = await profiles.get_for(auth_user.id, profile_id)
        await analytics.record(config.analytics, auth_user.id, "snapshot_exported")
        # The filename never includes the snapshot's (user-chosen) name.
        return Response(
            build_bundle(profile, set(data.groups)),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="profile-{profile_id}.profilestore.json"'},
        )

    @post("/profiles/import")
    async def import_bundle(
        self,
        data: ImportRequest,
        request: Request[Any, Any, Any],
        config: AppConfig,
        auth_user: User,
        profiles: ProfileService,
        guild_profiles: GuildProfileService,
        analytics: AnalyticsService,
    ) -> SnapshotView:
        """Save a share file as a new snapshot."""
        check_rate_limit(request, "profile_write")
        try:
            fields = parse_bundle(data.bundle.encode())
        except ValueError as exc:
            raise ClientException(detail=str(exc)) from exc
        await check_global_limit(config.limits, profiles, guild_profiles, auth_user.id)
        profile = await profiles.create_for(auth_user.id, data.name or "Imported profile", fields)
        await analytics.record(config.analytics, auth_user.id, "snapshot_imported")
        return (await profiles.views_for(auth_user.id, profile.id))[0]
