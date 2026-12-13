"""/api/cases (contracts/api.md, US6): the cases a user may read, and one case's overview."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.api.assistant import get_meeting_lookup
from app.db import get_db
from app.modules.access.matrix import Action
from app.modules.auth.dependencies import Current, require
from app.modules.cases_registry import overview

router = APIRouter(prefix="/cases")


@router.get("")
def list_cases(
    cur: Current = Depends(require(Action.CASE_READ)),
    db: Session = Depends(get_db),
) -> list[dict[str, Any]]:
    return overview.list_cases(db, cur.user)


@router.get("/{case_id}")
def get_case(
    case_id: Annotated[str, Path(pattern=r"^[A-Z]-\d{3}$")],
    cur: Current = Depends(require(Action.CASE_READ)),
    db: Session = Depends(get_db),
    meetings: Any = Depends(get_meeting_lookup),
) -> dict[str, Any]:
    return overview.case_detail(db, cur.user, case_id, meetings)
