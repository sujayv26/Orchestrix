"""Aggregate bounded UTC history. Never return account, project or request identifiers."""

from collections import Counter, defaultdict
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from statistics import median
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.core.config import Settings
from app.models import Activity, Membership, SampleProject, VerifiedEmail, Workspace
from app.plans.service import authorized_project
from app.workspace_models import WorkspaceAuditEvent as Audit

Seconds = Annotated[int, Field(ge=1, le=604800)]


class Trial(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    seconds: Seconds
    correct: bool
    corrections: int = Field(ge=0, le=1000)


class Pair(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consent: Literal[True]
    task: Literal["dependency", "assessment", "resolution", "preparation", "review"]
    manual: Trial
    assisted: Trial
    rating: int = Field(ge=1, le=5, strict=True)
    key: UUID


def record_read(db: Session, actor: UUID, project_id: UUID, kind: str) -> None:
    if "settings" not in db.info:
        return
    with db.begin():
        project = authorized_project(db, project_id, actor)
        db.add(
            Activity(
                id=uuid4(),
                actor=actor,
                space=project.workspace_id,
                project_id=project_id,
                kind=kind,
                outcome="completed",
            )
        )


MAX_ROWS = 25000
WORKFLOWS = {"question", "blocker", "brief", "report"}


def report(db: Session, config: Settings, space: UUID | None, days: int) -> dict[str, object]:
    # Granted production identities only. Local pilot fixtures are always labelled separately.
    today = datetime.now(UTC).date()
    first = today - timedelta(days=days - 1)
    since = datetime.combine(first, datetime.min.time(), UTC)
    window = min(since, datetime.combine(today - timedelta(days=29), datetime.min.time(), UTC))
    people = select(VerifiedEmail.user_id, VerifiedEmail.verified_at).where(
        VerifiedEmail.user_id.not_in(config.excluded_accounts | config.platform_admins)
    )
    if config.environment == "production":
        people = people.where(VerifiedEmail.user_id.in_(config.adoption_accounts))
    if space:
        people = people.join(Membership, Membership.user_id == VerifiedEmail.user_id).where(
            Membership.workspace_id == space, Membership.revoked_at.is_(None)
        )
    registered = dict(db.execute(people.limit(1001)).tuples().all())
    if len(registered) > 1000:
        raise APIError(409, "ANALYTICS_CAPACITY")
    projects = select(SampleProject.project_id)
    audit = select(Audit.created_at, Audit.actor_id, Audit.action, Audit.proposal_id).where(
        Audit.created_at >= window,
        Audit.actor_id.in_(registered.keys()),
        Audit.project_id.is_(None) | Audit.project_id.not_in(projects),
    )
    usage = select(Activity).where(
        Activity.at >= window,
        Activity.actor.in_(registered.keys()),
        Activity.project_id.is_(None) | Activity.project_id.not_in(projects),
    )
    spaces = (
        select(Workspace.id, func.count(Membership.user_id))
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(
            Workspace.archived_at.is_(None),
            Membership.revoked_at.is_(None),
            Membership.user_id.in_(registered.keys()),
        )
        .group_by(Workspace.id)
    )
    if space:
        audit = audit.where(Audit.workspace_id == space)
        usage = usage.where(Activity.space == space)
        spaces = spaces.where(Workspace.id == space)
    sizes = [size for _, size in db.execute(spaces.limit(5001))]
    events = db.execute(audit.order_by(Audit.created_at).limit(MAX_ROWS + 1)).all()
    actions = db.scalars(usage.limit(MAX_ROWS + 1)).all()
    if max(len(events), len(actions)) > MAX_ROWS or len(sizes) > 5000:
        raise APIError(409, "ANALYTICS_CAPACITY")
    daily: dict[date, Counter[str]] = {first + timedelta(days=i): Counter() for i in range(days)}
    active: dict[date, set[UUID]] = defaultdict(set)
    joins: dict[date, set[UUID]] = defaultdict(set)
    starts: dict[date, set[UUID]] = defaultdict(set)
    activated = set()
    onboarded = set()
    submitted: dict[UUID, datetime] = {}
    reviews: dict[date, list[float]] = defaultdict(list)
    runs: dict[date, list[int]] = defaultdict(list)
    turnaround = []
    durations = []
    pairs: dict[str, list[Pair]] = defaultdict(list)
    for at, actor, kind, proposal in events:
        day = at.astimezone(UTC).date()
        active[day].add(actor)
        if day not in daily:
            continue
        bucket = daily[day]
        if kind == "project.created":
            onboarded.add(actor)
            starts[day].add(actor)
            bucket["projects"] += 1
        if kind in {"workspace.created", "membership.added"}:
            activated.add(actor)
            joins[day].add(actor)
        if kind == "workspace.created":
            bucket["workspaces"] += 1
        if kind.startswith("task."):
            bucket["tasks"] += 1
        if kind in {"dependency.created", "dependency.removed"}:
            bucket["dependencies"] += 1
        if proposal and kind == "proposal.submitted":
            submitted[proposal] = at
            bucket["submitted"] += 1
        if proposal and kind in {
            "proposal.applied",
            "proposal.rejected",
            "proposal.changes_requested",
        }:
            bucket["decisions"] += 1
            bucket[kind.split(".")[1]] += 1
            if proposal in submitted:
                seconds = (at - submitted[proposal]).total_seconds()
                turnaround.append(seconds)
                reviews[day].append(seconds)
    for item in actions:
        day = item.at.astimezone(UTC).date()
        if item.outcome == "replay":
            continue
        active[day].add(item.actor)
        if day not in daily:
            continue
        bucket = daily[day]
        bucket[item.kind] += 1
        if item.kind in WORKFLOWS:
            bucket["runs"] += 1
            bucket[item.outcome] += 1
            if item.outcome == "completed":
                durations.append(item.duration_ms)
                runs[day].append(item.duration_ms)
        if item.kind == "pilot":
            pair = Pair.model_validate(item.measurements)
            pairs[pair.task].append(pair)
    cohort = returned = 0
    new_users = set()
    for user, at in registered.items():
        day = at.astimezone(UTC).date()
        if day in daily:
            new_users.add(user)
            daily[day]["verified"] += 1
            if day + timedelta(days=7) < today:
                cohort += 1
                daily[day]["eligible"] += 1
                if user in active[day + timedelta(days=7)]:
                    returned += 1
                    daily[day]["retained"] += 1
    for day, bucket in daily.items():
        bucket["active"] = len(active[day])
        bucket["onboarded"] = len(starts[day])
        bucket["activated"] = len(joins[day])
    totals = sum(daily.values(), Counter())
    for day, bucket in daily.items():
        if runs[day]:
            bucket["runtime"] = round(median(runs[day]))
        if reviews[day]:
            bucket["reviewtime"] = round(median(reviews[day]))

    def unique(n: int) -> int:
        return len(set().union(*(active[today - timedelta(days=i)] for i in range(n))))

    def middle(values: Sequence[float]) -> float | None:
        return round(median(values), 2) if values else None

    pilot = []
    for task, group in pairs.items():
        valid = [p for p in group if p.manual.correct and p.assisted.correct]
        pilot.append(
            {
                "task": task,
                "n": len(group),
                "valid": len(valid),
                "manual": middle([p.manual.seconds for p in valid]),
                "assisted": middle([p.assisted.seconds for p in valid]),
                "savings": middle(
                    [
                        (p.manual.seconds - p.assisted.seconds) * 100 / p.manual.seconds
                        for p in valid
                    ]
                ),
                "manualCorrect": sum(p.manual.correct for p in group),
                "assistedCorrect": sum(p.assisted.correct for p in group),
                "manualCorrections": sum(p.manual.corrections for p in group),
                "assistedCorrections": sum(p.assisted.corrections for p in group),
                "rating": median(p.rating for p in group),
            }
        )
    return {
        "population": "Admitted beta" if config.environment == "production" else "Local rehearsal",
        "accounts": len(registered),
        "personal": sizes.count(1),
        "team": len(sizes) - sizes.count(1),
        "new": len(new_users),
        "converted": len(new_users & activated & onboarded),
        "activated": len(activated),
        "onboarded": len(onboarded),
        "cohort": cohort,
        "returned": returned,
        "dau": unique(1),
        "wau": unique(7),
        "mau": unique(30),
        "turnaround": middle(turnaround),
        "duration": middle(durations),
        "pilot": pilot,
        "totals": dict(totals),
        "days": [{"date": d.isoformat(), "counts": dict(c)} for d, c in daily.items()],
    }
