"""Reserve a UTC day's worst-case allowance before any network operation."""

from datetime import UTC, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.agents.events import Route
from app.api.errors import APIError
from app.core.config import Settings
from app.llm.config import LLMSettings
from app.models import Activity
from app.plans.service import authorized_project
from app.workspaces import CONTRIBUTOR_ROLES, WorkspaceChange


class EvaluationGrant(BaseModel):
    """Injected by an operator for one approved project. Never accepted from HTTP."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    project_id: UUID
    actor_id: UUID
    model_settings: LLMSettings = Field(exclude=True, repr=False)
    max_micro_usd_per_token: int = Field(gt=0, le=1000000)
    daily_micro_usd: int = Field(gt=0, le=100000000)
    daily_tokens: int = Field(gt=0, le=10000000)


def reserve(
    db: Session,
    project_id: UUID,
    actor: WorkspaceChange,
    route: Route,
    live: EvaluationGrant | None,
) -> None:
    config: Settings | None = db.info.get("settings")
    if not config:
        if live:
            raise APIError(403, "LIVE_DISABLED")
        return
    tokens = cost = 0
    if live:
        model = live.model_settings
        if (
            route not in {"brief", "blocker"}
            or project_id != live.project_id
            or actor.actor_id != live.actor_id
            or not model.live_enabled
            or model.environment == "testing"
            or config.environment == "testing"
            or not model.token_budget
        ):
            raise APIError(403, "LIVE_DISABLED")
        tokens = model.token_budget
        cost = tokens * live.max_micro_usd_per_token
    with db.begin():
        project = authorized_project(db, project_id, actor.actor_id)
        if route in {"brief", "blocker"}:
            authorized_project(db, project_id, actor.actor_id, roles=CONTRIBUTOR_ROLES)
        db.execute(text("SELECT pg_advisory_xact_lock(62002)"))
        start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        today = select(func.count()).where(
            Activity.at >= start, Activity.kind.in_(["question", "blocker", "brief", "report"])
        )
        if (
            db.scalar(today.where(Activity.actor == actor.actor_id)) or 0
        ) >= config.workflows_per_user or (
            db.scalar(today.where(Activity.space == project.workspace_id)) or 0
        ) >= config.workflows_per_workspace:
            raise APIError(429, "WORKFLOW_LIMIT")
        if live:
            used, spent = db.execute(
                select(func.sum(Activity.tokens), func.sum(Activity.micro_usd)).where(
                    Activity.at >= start
                )
            ).one()
            if (used or 0) + tokens > live.daily_tokens or (
                spent or 0
            ) + cost > live.daily_micro_usd:
                raise APIError(429, "LIVE_BUDGET")
        db.add(
            Activity(
                id=actor.correlation_id,
                actor=actor.actor_id,
                space=project.workspace_id,
                project_id=project.id,
                kind=route,
                outcome="started",
                tokens=tokens,
                micro_usd=cost,
            )
        )


def finish(db: Session, key: UUID, outcome: str, ms: float) -> None:
    with db.begin():
        db.execute(
            update(Activity)
            .where(Activity.id == key)
            .values(outcome=outcome, duration_ms=round(ms))
        )
