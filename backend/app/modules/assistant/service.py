"""Ask one question in one scope (FR-001..FR-018; data-model.md Answer, Audit entry).

access check -> retrieve (scope filter first) -> live meeting via MCP (case scope) -> writer ->
verify -> audit ``assistant.ask`` in the request transaction -> Answer.
"""

from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy.orm import Session

from app.config import Settings
from app.errors import AssistantDisabled, AssistantFailed, CaseNotFound, KnowledgeBaseMissing
from app.modules import cases_registry
from app.modules.access import service as access
from app.modules.access.matrix import Action
from app.modules.assistant.llm import AnswerWriter, WriterError, WriterRequest
from app.modules.assistant.meetings import MeetingLookup
from app.modules.assistant.verification import InvalidAnswer, verify
from app.modules.audit.service import AuditWriter, Outcome
from app.modules.kb import index
from app.modules.kb.retrieval import Scope, retrieve
from app.modules.users.models import User

log = logging.getLogger("legaldesk.assistant")

AUDIT_ACTION = "assistant.ask"
NO_SOURCES_CASE = "לא נמצא במסמכי התיק מקור או סעיף שעוסק בשאלה זו."
NO_SOURCES_PUBLIC = "לא נמצא מידע מספיק במקורות הציבוריים שנאספו כדי לענות על שאלה זו."


class ScopeLeak(RuntimeError):
    """A passage outside the request scope was about to be sent to the writer (I8)."""


@dataclass(frozen=True)
class AskScope:
    kind: Literal["case", "public"]
    case_id: str | None = None


def _display(p: Any) -> dict[str, Any]:
    data = p.to_dict()
    data.pop("related", None)
    return data


def ask(
    db: Session,
    user: User,
    scope: AskScope,
    question: str,
    *,
    settings: Settings,
    writer: AnswerWriter | None,
    meetings: MeetingLookup | Any,
    audit: AuditWriter,
    request_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    if scope.kind == "case":
        if scope.case_id is None or cases_registry.get_case(scope.case_id) is None:
            raise CaseNotFound()
        access.ensure(user, Action.ASSISTANT_CASE_ASK, case_id=scope.case_id)
    else:
        access.ensure(user, Action.ASSISTANT_PUBLIC_ASK)
    if writer is None:
        raise AssistantDisabled()

    target_type = "case" if scope.kind == "case" else "public"
    retrieval_scope = Scope(scope.kind, scope.case_id)
    try:
        all_passages = index.load(settings.data_dir)
    except index.IndexMissing as exc:
        raise KnowledgeBaseMissing() from exc
    passages = retrieve(all_passages, retrieval_scope, question)
    if not all(retrieval_scope.admits(p) for p in passages):  # defensive (T039): never send
        raise ScopeLeak(f"passage outside scope {scope} reached the writer step")

    meeting = meetings(scope.case_id) if scope.kind == "case" else None

    if not passages and meeting is None:
        # Nothing to answer from: say so without asking the model (cannot invent anything).
        parts: list[dict[str, Any]] = []
        not_found = [NO_SOURCES_PUBLIC if scope.kind == "public" else NO_SOURCES_CASE]
        model = None
    else:
        request = WriterRequest(scope.kind, scope.case_id, question, passages, meeting)
        try:
            raw = writer.write(request)
            parts, not_found = verify(raw, passages, meeting)
        except (WriterError, InvalidAnswer) as exc:
            log.warning("assistant failed: %s", exc)
            db.rollback()
            audit.record_separately(
                actor=user.id,
                action=AUDIT_ACTION,
                outcome=Outcome.FAILURE,
                target_type=target_type,
                target_id=scope.case_id,
                details={"reason": str(exc)[:100], "retrieved": len(passages)},
                request_id=request_id,
            )
            raise AssistantFailed() from exc
        model = writer.model

    audit.record(
        db,
        actor=user,
        action=AUDIT_ACTION,
        target_type=target_type,
        target_id=scope.case_id,
        details={
            "retrieved": len(passages),
            "meeting_status": meeting["status"] if meeting else None,
            "verified_parts": sum(1 for p in parts if p["verified"]),
            "total_parts": len(parts),
        },
        request_id=request_id,
    )
    return {
        "scope": {"kind": scope.kind, "case_id": scope.case_id}
        if scope.kind == "case"
        else {"kind": "public"},
        "parts": parts,
        "not_found": not_found,
        "meeting": meeting,
        "retrieved": [_display(p) for p in passages],
        "model": model,
    }


def scopes_for(user: User) -> list[dict[str, str]]:
    cases = cases_registry.all_cases()
    return [
        {"case_id": c.case_id, "title": c.title}
        for c in cases.values()
        if access.can(user, Action.ASSISTANT_CASE_ASK, case_id=c.case_id).allowed
    ]
