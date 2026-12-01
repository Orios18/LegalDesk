"""Audit writer (constitution IV, research R4) and the audit-view query.

``record`` adds an entry to the caller's transaction, so the action and its entry commit or
roll back together (I5). ``record_separately`` commits on its own short transaction; it is used
only where there is no action to roll back: refused permission checks and failed sign-ins.
"""

import enum
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from fastapi import Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import new_session
from app.modules.audit.models import AuditEntry
from app.modules.users.models import User


class Outcome(enum.StrEnum):
    SUCCESS = "success"
    DENIED = "denied"
    FAILURE = "failure"


# Actions that may have no actor (data-model.md audit_entries.actor_user_id).
ACTORLESS_ACTIONS = {"auth.login_failed", "auth.login_rate_limited"}

AUDIT_PAGE_SIZE = 50


class AuditError(RuntimeError):
    pass


def _check_details(details: dict[str, Any]) -> None:
    """data-model.md audit_entries.details: never passwords or hashes."""

    def walk(value: Any) -> None:
        if isinstance(value, dict):
            for key, inner in value.items():
                if "password" in str(key).lower():
                    raise AuditError(f"audit details must not contain password fields: {key!r}")
                walk(inner)
        elif isinstance(value, list):
            for inner in value:
                walk(inner)

    walk(details)


def _build_entry(
    *,
    actor: User | int | None,
    action: str,
    outcome: Outcome,
    target_type: str | None,
    target_id: str | int | None,
    details: dict[str, Any] | None,
    attempted_username: str | None,
    request_id: uuid.UUID | None,
) -> AuditEntry:
    details = dict(details or {})
    _check_details(details)
    if actor is None and action not in ACTORLESS_ACTIONS and details.get("source") != "seed":
        raise AuditError(f"audit entry for {action!r} needs an actor")
    return AuditEntry(
        actor_user_id=actor.id if isinstance(actor, User) else actor,
        attempted_username=attempted_username,
        action=action,
        outcome=Outcome(outcome).value,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        details=details,
        request_id=request_id or uuid.uuid4(),
    )


class AuditWriter:
    """The one way to write audit entries. Replaceable in tests (fail-closed checks)."""

    def record(
        self,
        db: Session,
        *,
        actor: User | int | None,  # a user id is enough (e.g. after the request rolled back)
        action: str,
        outcome: Outcome = Outcome.SUCCESS,
        target_type: str | None = None,
        target_id: str | int | None = None,
        details: dict[str, Any] | None = None,
        attempted_username: str | None = None,
        request_id: uuid.UUID | None = None,
    ) -> None:
        entry = _build_entry(
            actor=actor,
            action=action,
            outcome=outcome,
            target_type=target_type,
            target_id=target_id,
            details=details,
            attempted_username=attempted_username,
            request_id=request_id,
        )
        db.add(entry)
        db.flush()  # surface insert errors now, before the action can commit

    def record_separately(self, **kwargs: Any) -> None:
        with new_session() as db:
            self.record(db, **kwargs)
            db.commit()


_default_writer = AuditWriter()


def get_audit_writer(request: Request) -> AuditWriter:
    """FastAPI dependency. Tests override it with a writer that fails."""
    return getattr(request.app.state, "audit_writer", _default_writer)


# ---------------------------------------------------------------- audit view


@dataclass
class AuditFilters:
    actor_id: int | None = None
    action: str | None = None
    date_from: datetime | None = None
    date_to: datetime | None = None


def list_entries(
    db: Session, filters: AuditFilters, page: int
) -> tuple[list[tuple[AuditEntry, User | None]], int]:
    conditions = []
    if filters.actor_id is not None:
        conditions.append(AuditEntry.actor_user_id == filters.actor_id)
    if filters.action:
        conditions.append(AuditEntry.action == filters.action)
    if filters.date_from is not None:
        conditions.append(AuditEntry.occurred_at >= filters.date_from)
    if filters.date_to is not None:
        conditions.append(AuditEntry.occurred_at <= filters.date_to)

    total = db.scalar(select(func.count()).select_from(AuditEntry).where(*conditions)) or 0
    rows = db.execute(
        select(AuditEntry, User)
        .outerjoin(User, User.id == AuditEntry.actor_user_id)
        .where(*conditions)
        .order_by(AuditEntry.occurred_at.desc(), AuditEntry.id.desc())
        .limit(AUDIT_PAGE_SIZE)
        .offset((page - 1) * AUDIT_PAGE_SIZE)
    ).all()
    return [(entry, user) for entry, user in rows], total
