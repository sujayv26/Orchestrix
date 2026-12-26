"""Proposal HTTP endpoints within the authenticated project API."""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from app.api.auth_routes import Actor, DBSession
from app.api.errors import APIError
from app.api.plan_routes import ExpectedVersion
from app.plans.schemas import PlanPage, PlanResult, VersionMeta
from app.proposals import approval, service
from app.proposals.schemas import (
    ApprovalOutcome,
    ApprovalRequest,
    BlockerFixture,
    DecisionType,
    DraftPatch,
    ManualDraft,
    ProposalContent,
    ProposalDiff,
    ProposalQuery,
    ProposalReviewSnapshot,
    ProposalSummary,
    ProposalView,
    ReviewedProposalView,
    ReviewReason,
)
from app.workspaces import WorkspaceChange

router = APIRouter(tags=["proposals"])
_KEY = re.compile(r"[A-Za-z0-9._:-]{1,128}")


def idempotency_key(
    keys: Annotated[list[str] | None, Header(alias="Idempotency-Key")] = None,
) -> str:
    if not keys:
        raise APIError(422, "MISSING_IDEMPOTENCY_KEY")
    if len(keys) != 1 or not _KEY.fullmatch(keys[0]):
        raise APIError(422, "INVALID_IDEMPOTENCY_KEY")
    return keys[0]


def proposal_actor(request: Request, actor: Actor) -> WorkspaceChange:
    return WorkspaceChange(actor.id, UUID(request.state.correlation_id))


RequestKey = Annotated[str, Depends(idempotency_key)]
ProposalActor = Annotated[WorkspaceChange, Depends(proposal_actor)]


@router.post("/projects/{project_id}/proposals", status_code=201)
def create_draft(
    project_id: UUID,
    data: ManualDraft | BlockerFixture,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
) -> PlanResult[ProposalView]:
    return service.create(db, project_id, actor, data, key)


@router.get("/projects/{project_id}/proposals")
def list_proposals(
    project_id: UUID,
    filters: Annotated[ProposalQuery, Query()],
    actor: Actor,
    db: DBSession,
) -> PlanPage[ProposalSummary]:
    return service.list_project(db, project_id, actor.id, filters)


@router.get("/projects/{project_id}/proposals/{proposal_id}/review")
def read_proposal_review(
    project_id: UUID, proposal_id: UUID, actor: Actor, db: DBSession
) -> PlanResult[ProposalReviewSnapshot]:
    proposal, diff, decision = service.read_review(db, proposal_id, actor.id, project_id=project_id)
    return PlanResult(
        data=ProposalReviewSnapshot(proposal=proposal, diff=diff, review_decision=decision),
        meta=VersionMeta(project_version=diff.project_version),
    )


@router.get("/plans/{proposal_id}")
def get_proposal(proposal_id: UUID, actor: Actor, db: DBSession) -> PlanResult[ProposalView]:
    return service.get(db, proposal_id, actor.id)


@router.get("/plans/{proposal_id}/diff")
def compare_proposal(proposal_id: UUID, actor: Actor, db: DBSession) -> PlanResult[ProposalDiff]:
    return service.compare(db, proposal_id, actor.id)


@router.patch("/plans/{proposal_id}")
def edit_proposal(
    proposal_id: UUID,
    data: DraftPatch,
    actor: ProposalActor,
    db: DBSession,
) -> PlanResult[ProposalView]:
    return service.edit(db, proposal_id, actor, data)


@router.post("/plans/{proposal_id}/validate")
def validate_proposal(
    proposal_id: UUID,
    actor: ProposalActor,
    db: DBSession,
) -> PlanResult[ProposalView]:
    return service.validate(db, proposal_id, actor)


@router.post("/plans/{proposal_id}/submit")
def submit_proposal(
    proposal_id: UUID,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
) -> PlanResult[ProposalView]:
    return service.submit(db, proposal_id, actor, key)


@router.post("/plans/{proposal_id}/approve")
def approve_proposal(
    proposal_id: UUID,
    actor: ProposalActor,
    db: DBSession,
    response: Response,
    data: ApprovalRequest | None = None,
    expected: ExpectedVersion = None,
) -> PlanResult[ApprovalOutcome]:
    result = approval.approve(db, proposal_id, actor, expected or [])
    response.headers["X-Project-Version"] = str(result.data.project_version)
    return result


@router.post("/plans/{proposal_id}/reject")
def reject_proposal(
    proposal_id: UUID, data: ReviewReason, actor: ProposalActor, db: DBSession
) -> PlanResult[ReviewedProposalView]:
    return approval.close_review(db, proposal_id, actor, DecisionType.REJECTED, data.reason)


@router.post("/plans/{proposal_id}/request-changes")
def request_proposal_changes(
    proposal_id: UUID, data: ReviewReason, actor: ProposalActor, db: DBSession
) -> PlanResult[ReviewedProposalView]:
    return approval.close_review(
        db, proposal_id, actor, DecisionType.CHANGES_REQUESTED, data.reason
    )


@router.post("/plans/{proposal_id}/revisions", status_code=201)
def revise_proposal(
    proposal_id: UUID,
    data: ProposalContent,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
) -> PlanResult[ProposalView]:
    return service.successor(db, proposal_id, actor, key, data)


@router.post("/plans/{proposal_id}/refresh", status_code=201)
def refresh_proposal(
    proposal_id: UUID,
    actor: ProposalActor,
    db: DBSession,
    key: RequestKey,
) -> PlanResult[ProposalView]:
    return service.successor(db, proposal_id, actor, key, None)
