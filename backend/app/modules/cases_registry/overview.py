"""Case overview for the cases pages (US6, FR-020, FR-021; contracts/api.md GET /api/cases).

Built from the mock registry, the same passage index the assistant uses (so the standing shown
here is the standing the assistant sees), and the live MCP meeting lookup.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import CaseNotFound, KnowledgeBaseMissing
from app.modules import cases_registry
from app.modules.access import service as access
from app.modules.access.matrix import Action
from app.modules.kb import index
from app.modules.kb.documents import Passage
from app.modules.users.models import User

DOC_ORDER = {"contract": 0, "addendum": 1, "draft": 2}


def _case_passages(case_id: str) -> list[Passage]:
    try:
        passages = index.load(get_settings().data_dir)
    except index.IndexMissing as exc:
        raise KnowledgeBaseMissing() from exc
    return [p for p in passages if p.collection == "case" and p.case_id == case_id]


def _lawyer_names(db: Session, usernames: tuple[str, ...]) -> list[str]:
    if not usernames:
        return []
    found = dict(
        db.execute(select(User.username, User.full_name).where(User.username.in_(usernames))).all()
    )
    return [found.get(u, u) for u in usernames]


def list_cases(db: Session, user: User) -> list[dict[str, Any]]:
    out = []
    for case in cases_registry.all_cases().values():
        if not access.can(user, Action.CASE_READ, case_id=case.case_id).allowed:
            continue
        out.append(
            {
                "case_id": case.case_id,
                "title": case.title,
                "assigned_lawyers": _lawyer_names(db, case.assigned_lawyers),
                "documents": len({p.doc_id for p in _case_passages(case.case_id)}),
            }
        )
    return out


def case_detail(
    db: Session, user: User, case_id: str, meetings: Callable[[str], dict[str, Any]]
) -> dict[str, Any]:
    case = cases_registry.get_case(case_id)
    if case is None:
        raise CaseNotFound()
    access.ensure(user, Action.CASE_READ, case_id=case_id)

    documents: dict[str, dict[str, Any]] = {}
    for p in _case_passages(case_id):
        doc = documents.setdefault(
            p.doc_id,
            {
                "doc_id": p.doc_id,
                "name": p.doc_name,
                "type": p.doc_type,
                "version": p.version,
                "signature_status": p.signature_status,
                "sections": [],
            },
        )
        doc["sections"].append(
            {
                "passage_id": p.passage_id,
                "page": p.page,
                "section": p.section,
                "title": p.section_title,
                "text": p.text,
                "standing": p.standing,
                "superseded_by": p.superseded_by,
            }
        )
    for doc in documents.values():
        doc["sections"].sort(key=lambda s: (s["page"] or 0, _section_key(s["section"])))
    ordered = sorted(documents.values(), key=lambda d: (DOC_ORDER.get(d["type"], 9), d["doc_id"]))
    return {
        "case_id": case.case_id,
        "title": case.title,
        "assigned_lawyers": _lawyer_names(db, case.assigned_lawyers),
        "documents": ordered,
        "meeting": meetings(case_id),
    }


def _section_key(section: str | None) -> tuple[int, str]:
    return (int(section), "") if section and section.isdigit() else (10**6, section or "")
