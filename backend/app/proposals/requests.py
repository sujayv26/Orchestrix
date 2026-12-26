"""Idempotent proposal writes with project-scoped replay."""

from hashlib import sha256
from json import dumps
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.errors import APIError
from app.proposal_models import ProposalRequest

RequestOperation = Literal["create", "submit", "refresh", "revision"]


def fingerprint(
    data: BaseModel | None, target: UUID | None, *, exclude: set[str] | None = None
) -> str:
    material = {
        "target": str(target) if target is not None else None,
        "body": data.model_dump(mode="json", exclude=exclude) if data is not None else None,
    }
    return sha256(dumps(material, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def claim(db: Session, project: UUID, actor: UUID, operation: RequestOperation, key: str) -> None:
    scope = f"orchestrix:proposal:{project}:{actor}:{operation}:{key}"
    lock_id = int.from_bytes(sha256(scope.encode()).digest()[:8], byteorder="big", signed=True)
    if not db.scalar(select(func.pg_try_advisory_xact_lock(lock_id))):
        raise APIError(409, "REQUEST_IN_PROGRESS")


def replay(
    db: Session,
    project: UUID,
    actor: UUID,
    operation: RequestOperation,
    key: str,
    expected: str,
) -> UUID | None:
    receipt = db.get(ProposalRequest, (project, actor, operation, key))
    if receipt is None:
        return None
    if receipt.fingerprint != expected:
        raise APIError(409, "IDEMPOTENCY_KEY_CONFLICT")
    return receipt.proposal_id
