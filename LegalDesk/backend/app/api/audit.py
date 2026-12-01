"""/api/audit (contracts/api.md). Read only; there are no write routes (I4)."""

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.modules.access.matrix import Action
from app.modules.audit.service import AUDIT_PAGE_SIZE, AuditFilters, list_entries
from app.modules.auth.dependencies import Current, require

router = APIRouter()


class Actor(BaseModel):
    id: int
    full_name: str


class AuditEntryOut(BaseModel):
    id: int
    occurred_at: datetime
    actor: Actor | None
    attempted_username: str | None
    action: str
    outcome: str
    target_type: str | None
    target_id: str | None
    details: dict[str, Any]


class AuditPage(BaseModel):
    items: list[AuditEntryOut]
    page: int
    page_size: int
    total: int


@router.get("/audit")
def read_audit(
    actor_id: int | None = None,
    action: str | None = Query(default=None, max_length=100),
    from_: datetime | None = Query(default=None, alias="from"),
    to: datetime | None = None,
    page: int = Query(default=1, ge=1),
    _: Current = Depends(require(Action.AUDIT_READ)),
    db: Session = Depends(get_db),
) -> AuditPage:
    rows, total = list_entries(db, AuditFilters(actor_id, action, from_, to), page)
    items = [
        AuditEntryOut(
            id=e.id,
            occurred_at=e.occurred_at,
            actor=Actor(id=u.id, full_name=u.full_name) if u else None,
            attempted_username=e.attempted_username,
            action=e.action,
            outcome=e.outcome,
            target_type=e.target_type,
            target_id=e.target_id,
            details=e.details or {},
        )
        for e, u in rows
    ]
    return AuditPage(items=items, page=page, page_size=AUDIT_PAGE_SIZE, total=total)
