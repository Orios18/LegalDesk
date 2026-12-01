"""Sign-in and sign-out (US1)."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.errors import InvalidCredentials, RateLimited
from app.modules.audit.service import AuditWriter, Outcome
from app.modules.auth import passwords, rate_limit, sessions
from app.modules.auth.models import UserSession
from app.modules.users.models import User


def normalize_username(username: str) -> str:
    return username.strip().casefold()


def login(
    db: Session, audit: AuditWriter, username: str, password: str, request_id: uuid.UUID
) -> tuple[User, str]:
    """Returns the user and a new session token. Commits on success.

    Every failure gives the same InvalidCredentials error (FR-004).
    """
    attempted = normalize_username(username)[:200]

    if rate_limit.is_limited(db, attempted):
        user = _find(db, attempted)
        audit.record_separately(
            actor=None,
            action="auth.login_rate_limited",
            outcome=Outcome.DENIED,
            attempted_username=attempted,
            target_type="user" if user else None,
            target_id=user.id if user else None,
            request_id=request_id,
        )
        raise RateLimited()

    user = _find(db, attempted)
    if user is None:
        passwords.verify_dummy(password)
        reason = "unknown_user"
    elif not passwords.verify_password(user.password_hash, password):
        reason = "bad_password"
    elif not user.is_active:
        reason = "user_disabled"
    else:
        reason = None

    if reason is not None:
        db.rollback()
        audit.record_separately(
            actor=None,
            action="auth.login_failed",
            outcome=Outcome.FAILURE,
            attempted_username=attempted,
            target_type="user" if user else None,
            target_id=user.id if user else None,
            details={"reason": reason},
            request_id=request_id,
        )
        raise InvalidCredentials()

    assert user is not None
    if passwords.needs_rehash(user.password_hash):
        user.password_hash = passwords.hash_password(password)
    token = sessions.create_session(db, user)
    audit.record(
        db,
        actor=user,
        action="auth.login_success",
        attempted_username=attempted,
        target_type="user",
        target_id=user.id,
        request_id=request_id,
    )
    db.commit()
    return user, token


def logout(
    db: Session, audit: AuditWriter, user: User, session: UserSession, request_id: uuid.UUID
) -> None:
    sessions.revoke(db, session)
    audit.record(
        db,
        actor=user,
        action="auth.logout",
        target_type="user",
        target_id=user.id,
        request_id=request_id,
    )
    db.commit()


def _find(db: Session, normalized_username: str) -> User | None:
    return db.scalar(select(User).where(func.lower(User.username) == normalized_username))
