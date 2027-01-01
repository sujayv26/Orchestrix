"""Preserve, generate and finalize without keeping a database transaction open across AI calls."""

from asyncio import timeout
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.evidence.embeddings import Embeddings
from app.evidence.schemas import EvidenceMode
from app.evidence.semantic import ranked_search
from app.llm.config import LLMSettings
from app.llm.contracts import FailureCode, ProviderFailure
from app.models import Project
from app.planning import interpretation, provider
from app.planning.context import (
    PlanningContext,
    attach_matches,
    build_context,
    evidence_query,
    require_sources,
    verify_retrieved,
)
from app.planning.models import PlanningAttempt
from app.planning.schemas import (
    BlockerOutput,
    BlockerRequest,
    BlockerRetry,
    BriefOutput,
    BriefRequest,
    BriefRetry,
    OriginalSource,
    PlanningKind,
    PlanningOptions,
    PlanningResult,
)
from app.plans.dependency_schemas import ProjectGraph
from app.plans.schemas import PlanResult
from app.plans.service import authorized_project, check_project_version
from app.proposal_models import Document, DocumentVersion
from app.proposals.requests import fingerprint
from app.proposals.service import stage_generated_draft
from app.proposals.validation import InvalidOperation
from app.workspaces import CONTRIBUTOR_ROLES, WorkspaceChange

RequestData = BriefRequest | BlockerRequest | BriefRetry | BlockerRetry
AttemptOperation = Literal["plan", "blocker", "retry_plan", "retry_blocker"]
AttemptKey = tuple[UUID, UUID, AttemptOperation, str]
_PROVIDER_SECONDS = 45
_RESERVATION_TTL = timedelta(minutes=2)
_MAX_ATTEMPTS = 8


class PlanningFailure(BaseModel):
    status_code: int
    code: str
    details: dict[str, str | int]


class Outcome(BaseModel):
    result: PlanningResult | None = None
    error: PlanningFailure | None = None

    def reply(self) -> PlanningResult:
        if self.error is not None:
            raise APIError(self.error.status_code, self.error.code, details=self.error.details)
        assert self.result is not None
        return self.result


@dataclass(frozen=True, slots=True)
class PreparedRun:
    key: AttemptKey
    source_id: UUID
    kind: PlanningKind
    raw: str = field(repr=False)
    options: PlanningOptions = field(repr=False)
    context: PlanningContext = field(repr=False)
    graph: PlanResult[ProjectGraph] = field(repr=False)
    evidence_mode: EvidenceMode = "keyword"


def _source(db: Session, project: Project, source_id: UUID) -> tuple[DocumentVersion, PlanningKind]:
    source = db.execute(
        select(DocumentVersion, Document.source_type)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            DocumentVersion.id == source_id,
            DocumentVersion.project_id == project.id,
            Document.project_id == project.id,
            Document.workspace_id == project.workspace_id,
            Document.archived_at.is_(None),
            Document.source_type.in_(("project_brief", "blocker_report")),
        )
    ).one_or_none()
    if source is None:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    version, kind = source
    if kind == "project_brief":
        return version, "project_brief"
    return version, "blocker_report"


def read_original(db: Session, project_id: UUID, source_id: UUID, actor: UUID) -> OriginalSource:
    with db.begin():
        project = authorized_project(
            db, project_id, actor, roles=CONTRIBUTOR_ROLES, include_archived=True
        )
        version, kind = _source(db, project, source_id)
        return OriginalSource(
            source_version_id=version.id, project_id=project.id, kind=kind, content=version.content
        )


def _preserve(
    db: Session, project: Project, actor: UUID, kind: PlanningKind, content: str
) -> DocumentVersion:
    document = Document(
        workspace_id=project.workspace_id,
        project_id=project.id,
        title="Original project brief" if kind == "project_brief" else "Original blocker report",
        source_type=kind,
        created_by=actor,
    )
    db.add(document)
    db.flush()
    version = DocumentVersion(
        document_id=document.id,
        project_id=project.id,
        version=1,
        content=content,
        content_hash=sha256(content.encode()).hexdigest(),
        created_by=actor,
    )
    db.add(version)
    db.flush()
    return version


def _failure(source_id: UUID, error: APIError) -> Outcome:
    return Outcome(
        error=PlanningFailure(
            status_code=error.status_code,
            code=error.code,
            details={**(error.public_details or {}), "source_version_id": str(source_id)},
        )
    )


def _expire(attempt: PlanningAttempt) -> Outcome:
    outcome = _failure(attempt.source_version_id, APIError(503, "AI_PROVIDER_UNAVAILABLE"))
    attempt.outcome = outcome.model_dump(mode="json")
    return outcome


def _retry_options(
    db: Session, project: Project, actor_id: UUID, data: BriefRetry, source_id: UUID, now: datetime
) -> PlanningOptions:
    history = db.scalars(
        select(PlanningAttempt)
        .where(
            PlanningAttempt.project_id == project.id,
            PlanningAttempt.source_version_id == source_id,
            PlanningAttempt.actor_id == actor_id,
        )
        .order_by(PlanningAttempt.expires_at.desc())
        .limit(_MAX_ATTEMPTS)
    ).all()
    if not history:
        raise APIError(404, "RESOURCE_NOT_FOUND")
    previous = history[0]
    if previous.outcome is None and previous.expires_at > now:
        raise APIError(409, "REQUEST_IN_PROGRESS")
    outcome = (
        _expire(previous) if previous.outcome is None else Outcome.model_validate(previous.outcome)
    )
    if outcome.result is not None and outcome.result.status != "clarification_required":
        raise APIError(409, "PLANNING_ALREADY_COMPLETED")
    if len(history) >= _MAX_ATTEMPTS:
        raise APIError(409, "PLANNING_RETRY_LIMIT")
    # A clarification continues the original decision. A failed call can be
    # deliberately restarted from the same input against a fresh project snapshot.
    if outcome.result is not None:
        check_project_version(project, previous.base_version)
        require_sources(db, project, [ref.document_version_id for ref in outcome.result.evidence])
        if isinstance(data, BlockerRetry) and outcome.result.candidates and data.task_id:
            if data.task_id not in {node.id for node in outcome.result.candidates}:
                raise APIError(422, "INVALID_TASK_REFERENCE")
    options = PlanningOptions.model_validate(previous.options).model_dump()
    options.update(data.model_dump(exclude_none=True, exclude={"source_version_id"}))
    return PlanningOptions.model_validate(options)


def _request_identity(data: RequestData) -> tuple[PlanningKind, AttemptOperation]:
    if isinstance(data, BlockerRetry):
        return "blocker_report", "retry_blocker"
    if isinstance(data, BriefRetry):
        return "project_brief", "retry_plan"
    if isinstance(data, BlockerRequest):
        return "blocker_report", "blocker"
    return "project_brief", "plan"


def reserve(
    db: Session, data: RequestData, actor: WorkspaceChange, key: str
) -> PreparedRun | Outcome:
    kind, operation = _request_identity(data)
    with db.begin():
        project_id = (
            db.scalar(
                select(DocumentVersion.project_id).where(
                    DocumentVersion.id == data.source_version_id
                )
            )
            if isinstance(data, BriefRetry)
            else data.project_id
        )
        if project_id is None:
            raise APIError(404, "RESOURCE_NOT_FOUND")
        project = authorized_project(
            db,
            project_id,
            actor.actor_id,
            roles=CONTRIBUTOR_ROLES,
            lock=True,
            include_archived=True,
        )
        identity: AttemptKey = (project.id, actor.actor_id, operation, key)
        # Preserve canonical fingerprints from before the optional mode was introduced.
        excluded = {"evidence_mode"} if data.evidence_mode is None else None
        digest = fingerprint(data, None, exclude=excluded)
        now = datetime.now(UTC)
        prior = db.get(PlanningAttempt, identity)
        if prior is not None:
            if prior.fingerprint != digest:
                raise APIError(409, "IDEMPOTENCY_KEY_CONFLICT")
            _source(db, project, prior.source_version_id)
            options = PlanningOptions.model_validate(prior.options)
            outcome = Outcome.model_validate(prior.outcome) if prior.outcome is not None else None
            if outcome is not None:
                if outcome.result is not None:
                    require_sources(
                        db,
                        project,
                        [
                            *options.source_version_ids,
                            *(match.document_version_id for match in outcome.result.evidence),
                        ],
                    )
                return outcome
            if prior.expires_at <= now:
                return _expire(prior)
            raise APIError(409, "REQUEST_IN_PROGRESS")

        if project.archived_at is not None:
            raise APIError(409, "PROJECT_ARCHIVED")
        if isinstance(data, BriefRetry):
            version, stored_kind = _source(db, project, data.source_version_id)
            if kind != stored_kind:
                raise APIError(404, "RESOURCE_NOT_FOUND")
            options = _retry_options(db, project, actor.actor_id, data, version.id, now)
        else:
            options = PlanningOptions.model_validate(
                data.model_dump(exclude={"project_id", "brief", "note"})
            )
            raw = data.brief if isinstance(data, BriefRequest) else data.note
            version = _preserve(db, project, actor.actor_id, kind, raw)
        attempt = PlanningAttempt(
            project_id=project.id,
            actor_id=actor.actor_id,
            operation=operation,
            key=key,
            fingerprint=digest,
            source_version_id=version.id,
            options=options.model_dump(mode="json"),
            base_version=project.version,
            expires_at=now + _RESERVATION_TTL,
        )
        db.add(attempt)
        try:
            context, graph = build_context(
                db,
                project,
                evidence_ids=options.source_version_ids,
                blocker_note=version.content if kind == "blocker_report" else None,
                task_id=options.task_id,
                report=version.content,
            )
        except APIError as error:
            outcome = _failure(version.id, error)
            attempt.outcome = outcome.model_dump(mode="json")
            return outcome
        return PreparedRun(identity, version.id, kind, version.content, options, context, graph)


def recheck_context(db: Session, run: PreparedRun, actor: WorkspaceChange) -> None:
    with db.begin():
        project = authorized_project(db, run.key[0], actor.actor_id, roles=CONTRIBUTOR_ROLES)
        check_project_version(project, run.context.project_version)
        _source(db, project, run.source_id)
        require_sources(db, project, run.context.evidence_ids)
        verify_retrieved(db, project, run.context.evidence)


async def call_provider(
    run: PreparedRun, correlation_id: UUID, live: LLMSettings | None = None
) -> BriefOutput | BlockerOutput | APIError:
    try:
        async with timeout(_PROVIDER_SECONDS):
            if live:
                return await provider.generate(run.kind, run.raw, run.context, correlation_id, live)
            return await provider.generate(run.kind, run.raw, run.context, correlation_id)
    except ProviderFailure as failure:
        if failure.code in (FailureCode.INVALID_RESPONSE, FailureCode.INCOMPLETE):
            return APIError(422, "INVALID_AI_OUTPUT")
        if failure.code == FailureCode.INPUT_LIMIT:
            return APIError(422, "PLANNING_CONTEXT_TOO_LARGE")
        return APIError(503, "AI_PROVIDER_UNAVAILABLE")
    except ValidationError:
        return APIError(422, "INVALID_AI_OUTPUT")
    except TimeoutError:
        return APIError(503, "AI_PROVIDER_UNAVAILABLE")


def enrich_evidence(
    db: Session,
    run: PreparedRun,
    actor: WorkspaceChange,
    mode: EvidenceMode,
    embeddings: Embeddings,
) -> PreparedRun | APIError:
    """Retrieve optional evidence after the original input and keyword snapshot are committed."""
    query, terms = evidence_query(run.context, run.raw)
    try:
        matches, delivered_mode = ranked_search(
            db,
            run.key[0],
            actor.actor_id,
            query,
            terms,
            5,
            mode,
            embeddings,
            roles=CONTRIBUTOR_ROLES,
            exact_ids=False,
        )
        context = attach_matches(run.context, run.options.source_version_ids, matches)
        with db.begin():
            db.connection(execution_options={"isolation_level": "REPEATABLE READ"})
            project = authorized_project(db, run.key[0], actor.actor_id, roles=CONTRIBUTOR_ROLES)
            check_project_version(project, context.project_version)
            _source(db, project, run.source_id)
            require_sources(db, project, context.evidence_ids)
            verify_retrieved(db, project, context.evidence)
        return replace(run, context=context, evidence_mode=delivered_mode)
    except APIError as error:
        return error


def finish(
    db: Session,
    run: PreparedRun,
    actor: WorkspaceChange,
    generated: BriefOutput | BlockerOutput | APIError,
) -> Outcome:
    with db.begin():
        project = authorized_project(
            db,
            run.key[0],
            actor.actor_id,
            roles=CONTRIBUTOR_ROLES,
            lock=True,
            include_archived=True,
        )
        _source(db, project, run.source_id)
        attempt = db.get(PlanningAttempt, run.key)
        assert attempt is not None
        if attempt.outcome is not None:
            return Outcome.model_validate(attempt.outcome)
        if attempt.expires_at <= datetime.now(UTC):
            return _expire(attempt)
        try:
            if isinstance(generated, APIError):
                raise generated
            if project.archived_at is not None:
                raise APIError(409, "PROJECT_ARCHIVED")
            check_project_version(project, attempt.base_version)
            require_sources(db, project, run.context.evidence_ids)
            verify_retrieved(db, project, run.context.evidence)
            options = run.options.model_copy(
                update={"source_version_ids": run.context.evidence_ids}
            )
            result = PlanningResult(
                status="analysis",
                intent="project_plan" if run.kind == "project_brief" else "blocker_report",
                source_version_id=run.source_id,
                base_version=attempt.base_version,
                evidence_mode=run.evidence_mode,
            )
            if isinstance(generated, BriefOutput) and run.kind == "project_brief":
                draft = interpretation.interpret_brief(
                    generated,
                    run.raw,
                    run.graph.data,
                    options,
                    result,
                    retrieved=run.context.evidence,
                )
            elif isinstance(generated, BlockerOutput) and run.kind == "blocker_report":
                draft = interpretation.interpret_blocker(
                    generated,
                    run.raw,
                    project.id,
                    run.graph,
                    options,
                    result,
                    retrieved=run.context.evidence,
                )
            else:
                raise APIError(422, "INVALID_AI_OUTPUT")
            if draft is not None:
                with db.begin_nested():
                    result.proposal_id = stage_generated_draft(db, project, actor, draft)
                result.status = "draft"
                result.state = "draft"
            outcome = Outcome(result=result)
        except InvalidOperation as error:
            index = error.issue.operation_index
            details: dict[str, str | int] = {}
            if index is not None:
                details["operation_index"] = index
            outcome = _failure(run.source_id, APIError(422, error.issue.code, details=details))
        except APIError as error:
            outcome = _failure(run.source_id, error)
        except ValidationError:
            outcome = _failure(run.source_id, APIError(422, "INVALID_AI_OUTPUT"))
        attempt.outcome = outcome.model_dump(mode="json")
        return outcome
