"""/api/assistant (specs/002-case-qa-assistant/contracts/api.md). Thin: rules live in the
assistant service and the Access module."""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.modules.access import service as access
from app.modules.access.matrix import Action
from app.modules.assistant import service
from app.modules.assistant.llm import AnswerWriter, ClaudeWriter
from app.modules.assistant.meetings import MeetingLookup
from app.modules.audit.service import AuditWriter, get_audit_writer
from app.modules.auth.dependencies import Current, require

router = APIRouter(prefix="/assistant")

MAX_QUESTION = 1000


class CaseScopeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["case"]
    case_id: Annotated[str, Field(pattern=r"^[A-Z]-\d{3}$")]


class PublicScopeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["public"]


class AskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scope: Annotated[CaseScopeIn | PublicScopeIn, Field(discriminator="kind")]
    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION)
    ]


@lru_cache
def _claude_writer(api_key: str, model: str, timeout: float) -> ClaudeWriter:
    return ClaudeWriter(api_key, model, timeout)


def get_answer_writer(request: Request) -> AnswerWriter | None:
    """None when the assistant is disabled. Tests set ``app.state.answer_writer``."""
    override = getattr(request.app.state, "answer_writer", None)
    if override is not None:
        return override
    settings = get_settings()
    if not settings.assistant_enabled:
        return None
    return _claude_writer(
        settings.anthropic_api_key, settings.assistant_model, settings.assistant_timeout_seconds
    )


def get_meeting_lookup(request: Request) -> Any:
    override = getattr(request.app.state, "meeting_lookup", None)
    return override or MeetingLookup(get_settings().mcp_timeout_seconds)


@router.get("/scopes")
def scopes(
    request: Request,
    cur: Current = Depends(require(Action.ASSISTANT_PUBLIC_ASK)),
) -> dict[str, Any]:
    return {
        "enabled": get_answer_writer(request) is not None,
        "cases": service.scopes_for(cur.user),
        "public": access.can(cur.user, Action.ASSISTANT_PUBLIC_ASK).allowed,
    }


@router.post("/ask")
def ask(
    body: AskIn,
    request: Request,
    # Everyone may reach this route; the case check (I7) runs in the service per case id.
    cur: Current = Depends(require(Action.ASSISTANT_PUBLIC_ASK)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
    writer: AnswerWriter | None = Depends(get_answer_writer),
    meetings: Any = Depends(get_meeting_lookup),
) -> dict[str, Any]:
    scope = service.AskScope(body.scope.kind, getattr(body.scope, "case_id", None))
    answer = service.ask(
        db,
        cur.user,
        scope,
        body.question,
        settings=get_settings(),
        writer=writer,
        meetings=meetings,
        audit=audit,
        request_id=getattr(request.state, "request_id", None),
    )
    db.commit()
    return answer
