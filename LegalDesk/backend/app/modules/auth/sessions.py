"""Server-side sessions (research R1, R12)."""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.modules.auth.models import UserSession
from app.modules.users.models import User

TOUCH_INTERVAL = timedelta(minutes=1)


def _hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def create_session(db: Session, user: User) -> str:
    """Returns the raw token for the cookie; only its hash is stored."""
    token = secrets.token_urlsafe(32)
    db.add(UserSession(token_hash=_hash_token(token), user_id=user.id))
    db.flush()
    return token


def resolve(db: Session, token: str | None) -> tuple[UserSession, User] | None:
    """Valid session and its active user, or None. Revokes a session found idle too long."""
    if not token:
        return None
    row = db.execute(
        select(UserSession, User)
        .join(User, User.id == UserSession.user_id)
        .where(UserSession.token_hash == _hash_token(token), UserSession.revoked_at.is_(None))
    ).first()
    if row is None:
        return None
    session, user = row
    now = datetime.now(UTC)
    idle_limit = timedelta(hours=get_settings().session_idle_hours)
    if now - session.last_seen_at > idle_limit:
        session.revoked_at = now
        db.commit()
        return None
    if not user.is_active:
        return None
    if now - session.last_seen_at > TOUCH_INTERVAL:
        session.last_seen_at = now
        db.commit()
    return session, user


def revoke(db: Session, session: UserSession) -> None:
    session.revoked_at = datetime.now(UTC)
    db.flush()


def revoke_all_for_user(db: Session, user_id: int, *, except_session_id: int | None = None) -> None:
    stmt = (
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=func.now())
    )
    if except_session_id is not None:
        stmt = stmt.where(UserSession.id != except_session_id)
    db.execute(stmt)
