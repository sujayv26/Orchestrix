"""Project grants, live access checks and transactional manual imports."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.browser_security import AttemptLimiter
from app.api.errors import APIError
from app.core.config import RepositoryGrant, Settings
from app.github import repository
from app.github.models import Connection, Receipt, Snapshot
from app.github.provider import Batch, GitHub, GitHubError, IssueProvider
from app.github.schemas import Detail, ImportRequest, IssueQuery, Result, Selection, Status, Summary
from app.models import Project
from app.plans.schemas import PlanPage
from app.plans.service import authorized_project
from app.workspaces import MANAGER_ROLES, WorkspaceChange, require_workspace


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
                return self._access().status()
            except APIError as error:
                if error.code == "GITHUB_NOT_GRANTED":
                    return Status(available=False)
                raise

    def _request(self, access: Access, page: int | None = None) -> Batch | None:
        if not self.integration.limiter.allow(
            (("user", str(self.actor.actor_id), 30), ("all", "", 300))
        ):
            raise APIError(429, "GITHUB_RATE_LIMITED", details={"retry_after": 60})
        try:
            if page is not None:
                batch = access.provider.retrieve(access.grant, page)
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
            added = repository.insert_new(
                self.db, self.project_id, access.grant.repository_id, batch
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

    def _verify_read(self) -> UUID:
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
        generation = self._verify_read()
        with self.db.begin():
            grant = self._read_grant(generation)
            return repository.list_issues(self.db, self.project_id, grant.repository_id, query)

    def detail(self, issue_id: UUID) -> Detail:
        generation = self._verify_read()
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
