"""Proposal HTTP endpoints within the authenticated project API."""

import re
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request

from app.api.auth_routes import Actor, DBSession
from app.api.errors import APIError
from app.plans.schemas import PlanPage, PlanResult
from app.proposals import service
from app.proposals.schemas import (
    BlockerFixture,
    DraftPatch,
    ManualDraft,
    ProposalContent,
    ProposalDiff,
    ProposalQuery,
    ProposalSummary,
    ProposalView,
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
