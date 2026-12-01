"""Request dependencies: the signed-in user and ``require(action)`` (FR-008, constitution III)."""

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import NotAuthenticated
from app.modules.access import service as access
from app.modules.access.matrix import Action
from app.modules.auth import sessions
from app.modules.auth.models import UserSession
from app.modules.users.models import User


@dataclass
class Current:
    user: User
    session: UserSession


def current(request: Request, db: Session = Depends(get_db)) -> Current:
    """Re-reads the session and the user on every request, so disabling a user or changing
    their role takes effect on their next request."""
    token = request.cookies.get(get_settings().session_cookie_name)
    resolved = sessions.resolve(db, token)
    if resolved is None:
        raise NotAuthenticated()
    session, user = resolved
    request.state.user_id = user.id
    return Current(user=user, session=session)


def require(action: Action) -> Callable[..., Current]:
    """Route dependency: signed in AND allowed by the matrix for ``action``.

    Target rules (T1–T3) that need the loaded target are checked again in the service.
    """

    def dependency(cur: Current = Depends(current)) -> Current:
        access.ensure(cur.user, action)
        return cur

    dependency.legaldesk_action = action  # type: ignore[attr-defined]  # read by route tests
    return dependency
