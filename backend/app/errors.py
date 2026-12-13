"""Error codes from contracts/api.md and their HTTP handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("legaldesk")


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    message = "אירעה שגיאה. הפעולה לא בוצעה."

    def __init__(self, message: str | None = None, details: dict[str, Any] | None = None):
        super().__init__(message or self.message)
        if message:
            self.message = message
        self.details = details


class InvalidCurrentPassword(AppError):
    status_code, code, message = 400, "invalid_current_password", "הסיסמה הנוכחית שגויה."


class NotAuthenticated(AppError):
    status_code, code, message = 401, "not_authenticated", "יש להתחבר מחדש."


class InvalidCredentials(AppError):
    status_code, code, message = 401, "invalid_credentials", "שם המשתמש או הסיסמה שגויים."


class Forbidden(AppError):
    status_code, code, message = 403, "forbidden", "אין לך הרשאה לבצע פעולה זו."

    def __init__(
        self,
        action: str,
        reason: str,
        target_type: str | None = None,
        target_id: int | str | None = None,
    ):
        super().__init__(details={"action": action, "reason": reason})
        self.action = action
        self.reason = reason
        self.target_type = target_type
        self.target_id = target_id


class NotFound(AppError):
    status_code, code, message = 404, "not_found", "הפריט לא נמצא."


class StaleVersion(AppError):
    status_code, code, message = (
        409,
        "stale_version",
        "הנתונים שונו על ידי משתמש אחר. יש לטעון מחדש את הדף.",
    )


class UsernameTaken(AppError):
    status_code, code, message = 409, "username_taken", "שם המשתמש כבר קיים."


class RateLimited(AppError):
    status_code, code, message = (
        429,
        "rate_limited",
        "יותר מדי ניסיונות כושלים. נסו שוב מאוחר יותר.",
    )


class CaseNotFound(AppError):
    status_code, code, message = 404, "case_not_found", "התיק לא נמצא."


class AssistantDisabled(AppError):
    status_code, code, message = (
        503,
        "assistant_disabled",
        "העוזר אינו מוגדר (לא הוגדר מפתח למודל השפה).",
    )


class AssistantFailed(AppError):
    status_code, code, message = (
        502,
        "assistant_failed",
        "לא ניתן היה להפיק תשובה מבוססת מקורות. אפשר לנסות שוב.",
    )


class KnowledgeBaseMissing(AppError):
    status_code, code, message = (
        503,
        "kb_index_missing",
        "אינדקס מאגר הידע לא נבנה. יש להריץ: uv run python -m app.modules.kb.index",
    )


def _body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    return {"code": code, "message": message, "details": details}


def _audit_denial(request: Request, exc: Forbidden) -> None:
    """Undo the request's transaction first, then record the denial on its own (research R4).

    If the denial cannot be recorded, the request is still denied (fail closed).
    """
    from app.modules.audit.service import Outcome, get_audit_writer

    db = getattr(request.state, "db", None)
    if db is not None:
        db.rollback()
    user_id = getattr(request.state, "user_id", None)
    if user_id is None:
        return
    try:
        get_audit_writer(request).record_separately(
            actor=user_id,
            action="access.denied",
            outcome=Outcome.DENIED,
            target_type=exc.target_type,
            target_id=exc.target_id,
            details={"action": exc.action, "reason": exc.reason},
            request_id=getattr(request.state, "request_id", None),
        )
    except Exception:
        log.exception("could not record access.denied; request stays denied")


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError) -> JSONResponse:
        if isinstance(exc, Forbidden):
            _audit_denial(request, exc)
            # Do not tell the caller which rule failed.
            return JSONResponse(status_code=403, content=_body(exc.code, exc.message))
        return JSONResponse(
            status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details)
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {"loc": [str(p) for p in err.get("loc", [])], "msg": err.get("msg")}
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content=_body("validation_error", "הנתונים שהוזנו אינם תקינים.", {"fields": fields}),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        codes = {404: "not_found", 405: "method_not_allowed"}
        return JSONResponse(
            status_code=exc.status_code,
            content=_body(codes.get(exc.status_code, "http_error"), str(exc.detail)),
        )

    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception) -> JSONResponse:
        log.exception("unhandled error; transaction rolled back", exc_info=exc)
        db = getattr(request.state, "db", None)
        if db is not None:
            db.rollback()
        return JSONResponse(status_code=500, content=_body(AppError.code, AppError.message))
