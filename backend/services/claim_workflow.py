"""Claim approval/rejection workflow.

Single source of truth for the allowed status transitions and the audit record,
shared by the approve and reject endpoints. Concurrent decisions are prevented
with a conditional UPDATE: only one request can move a claim out of 'pending'.
"""

from datetime import datetime
from typing import Optional

from sqlalchemy import update
from sqlalchemy.orm import Session

from models import models


class ClaimWorkflowError(Exception):
    """Raised when a claim cannot be decided (mapped to HTTP by the route)."""

    def __init__(self, status_code: int, detail: str):
        self.status_code = status_code
        self.detail = detail
        super().__init__(detail)


# P0 workflow: pending -> approved | rejected; approved/rejected are terminal.
ALLOWED_TRANSITIONS = {
    "pending": {"approved", "rejected"},
    "approved": set(),
    "rejected": set(),
}


def decide_claim(
    db: Session,
    claim_id: int,
    new_status: str,
    actor: models.User,
    note: Optional[str] = None,
) -> models.Claim:
    """Apply a decision and write an audit row in one transaction.

    Raises ClaimWorkflowError (404 / 409) for unknown claims or illegal
    transitions. On success the status change and audit row commit together.
    """
    if new_status not in ("approved", "rejected"):
        raise ClaimWorkflowError(400, "New status must be 'approved' or 'rejected'.")

    claim = db.get(models.Claim, claim_id)
    if claim is None:
        raise ClaimWorkflowError(404, "Claim not found")

    previous_status = claim.status
    if new_status not in ALLOWED_TRANSITIONS.get(previous_status, set()):
        raise ClaimWorkflowError(
            409,
            f"Claim is already {previous_status}; only pending claims can be decided.",
        )

    # Conditional update as a row-level guard: if another manager already decided
    # this claim between our read and write, rowcount is 0 and we 409 instead of
    # overwriting a newer decision.
    result = db.execute(
        update(models.Claim)
        .where(models.Claim.id == claim_id, models.Claim.status == previous_status)
        .values(status=new_status)
    )
    db.flush()

    if result.rowcount == 0:
        db.rollback()
        current = db.get(models.Claim, claim_id)
        if current is None:
            raise ClaimWorkflowError(404, "Claim not found")
        raise ClaimWorkflowError(
            409,
            f"Claim is already {current.status}; only pending claims can be decided.",
        )

    db.add(
        models.ClaimAuditLog(
            claim_id=claim.id,
            actor_id=actor.id,
            action=new_status,
            previous_status=previous_status,
            new_status=new_status,
            note=note,
            created_at=datetime.utcnow(),
        )
    )
    db.commit()
    db.refresh(claim)
    return claim