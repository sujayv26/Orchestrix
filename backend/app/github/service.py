"""Project grants, live access checks and transactional manual imports."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.browser_security import AttemptLimiter
from app.api.errors import APIError
from app.core.config import RepositoryGrant, Settings
from app.github import repository
from app.github.models import Connection, Receipt, RevisionData, Snapshot, SyncRun
from app.github.provider import Batch, GitHub, GitHubError, IssueProvider
from app.github.schemas import (
    Detail,
    ImportRequest,
    IssueQuery,
    Result,
    Revision,
    Selection,
    Status,
    Summary,
    SyncRequest,
    SyncResult,
)
from app.models import Project
from app.plans.schemas import PlanPage
from app.plans.service import authorized_project
from app.proposal_models import DocumentVersion
from app.workspaces import MANAGER_ROLES, WorkspaceChange, require_workspace


class Installations:
    """Never fall back to another tenant's token. Recheck expiry even on cached clients."""

    def __init__(self, settings: Settings):
        self.clients = {
            (i.workspace_id, i.project_id, i.repository_id): (
                i.expires_at,
                GitHub(i.token, settings.github_timeout_seconds),
            )
            for i in settings.github_installations
        }

    def client(self, grant: RepositoryGrant) -> GitHub:
        pair = self.clients.get((grant.workspace_id, grant.project_id, grant.repository_id))
        if pair is None or pair[0] <= datetime.now(UTC) + timedelta(seconds=15):
            raise GitHubError("GITHUB_ACCESS_DENIED")
        return pair[1]

    def verify(self, grant: RepositoryGrant) -> None:
        self.client(grant).verify(grant)

    def retrieve(self, grant: RepositoryGrant, page: int) -> Batch:
        return self.client(grant).retrieve(grant, page)

    def changes(self, grant: RepositoryGrant, page: int, since: datetime | None) -> Batch:
        return self.client(grant).changes(grant, page, since)


class Integration:
    """One instance per app. No browser-supplied credentials, hosts or repository paths."""

    def __init__(
        self,
        grants: tuple[RepositoryGrant, ...],
        provider: IssueProvider | None,
        *,
        simulated: bool = False,
    ):
        self.simulated = simulated
        self.grants = {grant.project_id: grant for grant in grants}
        self.provider = provider
        self.limiter = AttemptLimiter(60)

    @classmethod
    def configure(cls, settings: Settings) -> "Integration":
        if settings.github_installations:
            return cls(settings.github_grants, Installations(settings))
        token = settings.github_token
        return cls(
            settings.github_grants,
            GitHub(token, settings.github_timeout_seconds) if token else None,
        )


@dataclass
class Access:
    project: Project
    grant: RepositoryGrant
    provider: IssueProvider
    connection: Connection | None
    admin: bool
    manager: bool
    simulated: bool

    @property
    def generation(self) -> UUID | None:
        return self.connection.connection_id if self.connection else None

    def status(self) -> Status:
        return Status(
            available=True,
            simulated=self.simulated,
            repository=self.grant.repository,
            repository_id=str(self.grant.repository_id),
            connection_id=self.generation,
            connected_at=self.connection.connected_at
            if self.connection and self.generation
            else None,
            can_configure=self.admin,
            can_import=self.manager,
        )


@dataclass
class Workspace:
    db: Session
    project_id: UUID
    actor: WorkspaceChange
    integration: Integration
    reauthenticate: Callable[[], None]

    def _access(self, *, lock: bool = False, admin: bool = False, manager: bool = False) -> Access:
        project = authorized_project(self.db, self.project_id, self.actor.actor_id, lock=lock)
        grant = self.integration.grants.get(project.id)
        provider = self.integration.provider
        if (
            not grant
            or not provider
            or grant.workspace_id != project.workspace_id
            or self.actor.actor_id not in grant.user_ids
        ):
            raise APIError(403, "GITHUB_NOT_GRANTED")
        member = require_workspace(
            self.db, project.workspace_id, self.actor.actor_id, administrator=admin
        ).membership
        can_import = member.role in MANAGER_ROLES
        if manager and not can_import:
            raise APIError(403, "ACCESS_DENIED")
        connection = self.db.get(Connection, self.project_id)
        if connection and (
            connection.repository_id != grant.repository_id
            or connection.repository.lower() != grant.repository.lower()
        ):
            raise APIError(409, "GITHUB_BINDING_CONFLICT")
        return Access(
            project,
            grant,
            provider,
            connection,
            member.is_workspace_admin,
            can_import,
            self.integration.simulated,
        )

    def status(self) -> Status:
        with self.db.begin():
            try:
                access = self._access()
                status = access.status()
                if access.generation:
                    last = repository.latest_run(self.db, self.project_id, access.generation)
                    if last:
                        status.last_sync = SyncResult.model_validate(last)
                return status
            except APIError as error:
                if error.code == "GITHUB_NOT_GRANTED":
                    return Status(available=False)
                raise

    def _request(
        self,
        access: Access,
        page: int | None = None,
        *,
        sync: bool = False,
        since: datetime | None = None,
    ) -> Batch | None:
        if not self.integration.limiter.allow(
            (("user", str(self.actor.actor_id), 30), ("all", "", 300))
        ):
            raise APIError(429, "GITHUB_RATE_LIMITED", details={"retry_after": 60})
        try:
            if page is not None:
                batch = (
                    access.provider.changes(access.grant, page, since)
                    if sync
                    else access.provider.retrieve(access.grant, page)
                )
            else:
                access.provider.verify(access.grant)
                batch = None
        except GitHubError as exc:
            code = {
                "GITHUB_TIMEOUT": 504,
                "GITHUB_ACCESS_DENIED": 403,
                "GITHUB_RATE_LIMITED": 429,
                "GITHUB_UNAVAILABLE": 503,
            }.get(exc.code, 502)
            raise APIError(
                code,
                exc.code,
                details={"retry_after": exc.retry_after} if exc.retry_after is not None else None,
            ) from None
        self.reauthenticate()
        return batch

    def _audit(self, access: Access, action: str, entity: UUID, **counts: int) -> None:
        project = access.project
        self.actor.audit(
            self.db,
            project.workspace_id,
            action,
            entity,
            {
                "project_version_before": project.version,
                "project_version_after": project.version,
                "after": counts,
            },
            project_id=project.id,
        )

    def verify(self, selection: Selection, *, connect: bool) -> Status:
        with self.db.begin():
            before = self._access(admin=connect, manager=True)
            if selection.repository_id != str(before.grant.repository_id):
                raise APIError(403, "GITHUB_NOT_GRANTED")
            generation = before.generation
        # Never hold a database connection or a project lock across provider I/O.
        self._request(before)
        try:
            with self.db.begin():
                access = self._access(lock=connect, admin=connect, manager=True)
                if generation != access.generation:
                    raise APIError(409, "GITHUB_CONNECTION_CHANGED")
                if connect and not access.generation:
                    row = access.connection or Connection(
                        project_id=self.project_id,
                        workspace_id=access.project.workspace_id,
                        repository_id=access.grant.repository_id,
                        repository=access.grant.repository,
                    )
                    row.connection_id = uuid4()
                    row.connected_at = datetime.now(UTC)
                    self.db.add(row)
                    access.connection = row
                    self._audit(access, "github.connected", row.connection_id)
                return access.status()
        except IntegrityError:
            raise APIError(409, "GITHUB_BINDING_CONFLICT") from None

    def disconnect(self, connection_id: UUID) -> Status:
        with self.db.begin():
            access = self._access(lock=True, admin=True)
            if access.connection and access.generation:
                if connection_id != access.generation:
                    raise APIError(409, "GITHUB_CONNECTION_CHANGED")
                access.connection.connection_id = None
                self._audit(access, "github.disconnected", connection_id)
            return access.status()

    def _receipt(self, access: Access, data: ImportRequest) -> Result | None:
        if access.generation != data.connection_id:
            raise APIError(409, "GITHUB_CONNECTION_CHANGED")
        row = self.db.get(Receipt, (self.project_id, self.actor.actor_id, data.request_id))
        if row and (data.page != row.page or data.connection_id != row.connection_id):
            raise APIError(409, "GITHUB_REQUEST_CONFLICT")
        return Result.model_validate(row) if row else None

    def ingest(self, data: ImportRequest) -> Result:
        with self.db.begin():
            before = self._access(manager=True)
            replay = self._receipt(before, data)
            if replay:
                return replay
        batch = self._request(before, data.page)
        assert batch is not None
        with self.db.begin():
            access = self._access(lock=True, manager=True)
            replay = self._receipt(access, data)
            if replay:
                return replay
            added, _, _ = repository.persist(
                self.db, access.grant, self.actor.actor_id, batch, sync=False
            )
            row = Receipt(
                project_id=self.project_id,
                actor_id=self.actor.actor_id,
                request_id=data.request_id,
                connection_id=data.connection_id,
                page=data.page,
                scanned=batch.scanned,
                imported=added,
                skipped=batch.scanned - added,
                next_page=batch.next_page,
            )
            self.db.add(row)
            self._audit(
                access, "github.imported", data.request_id, imported=added, skipped=row.skipped
            )
            self.db.flush()
            return Result.model_validate(row)

    def _sync_receipt(self, access: Access, data: SyncRequest) -> SyncResult | None:
        if data.connection_id != access.generation:
            raise APIError(409, "GITHUB_CONNECTION_CHANGED")
        row = self.db.scalar(
            select(SyncRun).where(
                SyncRun.project_id == self.project_id,
                SyncRun.actor_id == self.actor.actor_id,
                SyncRun.request_id == data.request_id,
            )
        )
        if row and row.connection_id != data.connection_id:
            raise APIError(409, "GITHUB_REQUEST_CONFLICT")
        return SyncResult.model_validate(row) if row else None

    def synchronize(self, data: SyncRequest) -> SyncResult:
        with self.db.begin():
            before = self._access(manager=True)
            replay = self._sync_receipt(before, data)
            if replay:
                return replay
            last = repository.latest_run(self.db, self.project_id, data.connection_id)
            baseline = last.id if last else None
            page = last.next_page if last else 1
            since = last.since if last else None
        batch = self._request(before, page, sync=True, since=since)
        assert batch is not None
        with self.db.begin():
            access = self._access(lock=True, manager=True)
            replay = self._sync_receipt(access, data)
            if replay:
                return replay
            current = repository.latest_run(self.db, self.project_id, data.connection_id)
            if (current.id if current else None) != baseline:
                raise APIError(409, "GITHUB_SYNC_CONFLICT")
            new, updated, unchanged = repository.persist(
                self.db, access.grant, self.actor.actor_id, batch, sync=True
            )
            # Re-read the boundary second. Use page offsets only when a full batch
            # cannot move the time boundary forward (ties or pull requests).
            times = [i.updated_at for i in batch.issues]
            next_page = batch.next_page or 1
            if times and times == sorted(times):
                boundary = times[-1].replace(microsecond=0) - timedelta(seconds=1)
                if since is None or boundary > since:
                    since = boundary
                    next_page = 1
            run = SyncRun(
                project_id=self.project_id,
                actor_id=self.actor.actor_id,
                connection_id=data.connection_id,
                request_id=data.request_id,
                scanned=batch.scanned,
                imported=new,
                updated=updated,
                unchanged=unchanged,
                since=since,
                next_page=next_page,
                has_more=batch.next_page is not None,
            )
            self.db.add(run)
            self._audit(
                access,
                "github.synchronized",
                data.request_id,
                imported=new,
                updated=updated,
                unchanged=unchanged,
            )
            self.db.flush()
            return SyncResult.model_validate(run)

    def runs(self, before: int | None) -> list[SyncResult]:
        generation = self.verify_read()
        with self.db.begin():
            self._read_grant(generation)
            query = select(SyncRun).where(SyncRun.project_id == self.project_id)
            if before is not None:
                query = query.where(SyncRun.id < before)
            return [
                SyncResult.model_validate(r)
                for r in self.db.scalars(query.order_by(SyncRun.id.desc()).limit(20))
            ]

    def revisions(self, issue_id: UUID, before: int | None) -> list[Revision]:
        generation = self.verify_read()
        with self.db.begin():
            grant = self._read_grant(generation)
            row = self.db.scalar(
                select(Snapshot).where(
                    Snapshot.id == issue_id,
                    Snapshot.project_id == self.project_id,
                    Snapshot.repository_id == grant.repository_id,
                )
            )
            if not row:
                raise APIError(404, "RESOURCE_NOT_FOUND")
            query = (
                select(DocumentVersion, RevisionData)
                .join(RevisionData, RevisionData.version_id == DocumentVersion.id)
                .where(
                    DocumentVersion.project_id == self.project_id,
                    DocumentVersion.document_id == issue_id,
                    RevisionData.project_id == self.project_id,
                )
            )
            if before is not None:
                query = query.where(DocumentVersion.version < before)
            return [
                Revision.model_validate(
                    dict(
                        **revision.payload,
                        id=row.id,
                        number=str(row.number),
                        external_id=str(row.external_id),
                        created_at=row.created_at,
                        imported_at=row.imported_at,
                        repository_id=str(grant.repository_id),
                        repository=grant.repository,
                        source_url=f"https://github.com/{grant.repository}/issues/{row.number}",
                        document_version_id=v.id,
                        version=v.version,
                        captured_at=v.created_at,
                    )
                )
                for v, revision in self.db.execute(
                    query.order_by(DocumentVersion.version.desc()).limit(10)
                )
            ]

    def verify_read(self) -> UUID:
        with self.db.begin():
            access = self._access()
            generation = access.generation
            if generation is None:
                raise APIError(409, "GITHUB_NOT_CONNECTED")
        self._request(access)
        return generation

    def _read_grant(self, generation: UUID) -> RepositoryGrant:
        access = self._access()
        if access.generation != generation:
            raise APIError(409, "GITHUB_CONNECTION_CHANGED")
        return access.grant

    def issues(self, query: IssueQuery) -> PlanPage[Summary]:
        generation = self.verify_read()
        with self.db.begin():
            grant = self._read_grant(generation)
            return repository.list_issues(self.db, self.project_id, grant.repository_id, query)

    def detail(self, issue_id: UUID) -> Detail:
        generation = self.verify_read()
        with self.db.begin():
            grant = self._read_grant(generation)
            row = self.db.scalar(
                select(Snapshot).where(
                    Snapshot.project_id == self.project_id,
                    Snapshot.repository_id == grant.repository_id,
                    Snapshot.id == issue_id,
                )
            )
            if not row:
                raise APIError(404, "RESOURCE_NOT_FOUND")
            return Detail(
                **repository.summary(row).model_dump(),
                external_id=str(row.external_id),
                repository=grant.repository,
                repository_id=str(grant.repository_id),
                source_url=f"https://github.com/{grant.repository}/issues/{row.number}",
                body=row.body,
                labels=row.labels,
                assignees=row.assignees,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
