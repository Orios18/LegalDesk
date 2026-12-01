"""Sign-in rate limit: counts recent ``auth.login_failed`` audit entries (research R3)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.modules.audit.models import AuditEntry


def recent_failures(db: Session, username: str) -> int:
    window = timedelta(minutes=get_settings().login_window_minutes)
    since = datetime.now(UTC) - window
    return (
        db.scalar(
            select(func.count())
            .select_from(AuditEntry)
            .where(
                AuditEntry.action == "auth.login_failed",
                AuditEntry.attempted_username == username,
                AuditEntry.occurred_at > since,
            )
        )
        or 0
    )


def is_limited(db: Session, username: str) -> bool:
    return recent_failures(db, username) >= get_settings().login_max_failures
