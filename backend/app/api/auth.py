"""/api/auth and /api/me (contracts/api.md)."""

from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.modules.access.matrix import Action, permissions_for
from app.modules.audit.service import AuditWriter, get_audit_writer
from app.modules.auth import service as auth
from app.modules.auth.dependencies import Current, require
from app.modules.users.models import Role, User
from app.modules.users.schemas import PasswordChange
from app.modules.users.service import UserService

router = APIRouter()


class LoginBody(BaseModel):
    username: str = Field(min_length=1, max_length=200)
    password: str = Field(min_length=1, max_length=256)


class Me(BaseModel):
    id: int
    full_name: str
    username: str
    role: Role
    permissions: list[str]


def _me(user: User) -> Me:
    return Me(
        id=user.id,
        full_name=user.full_name,
        username=user.username,
        role=user.role,
        permissions=permissions_for(user.role),
    )


@router.post("/auth/login")
def login(
    body: LoginBody,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> Me:
    user, token = auth.login(db, audit, body.username, body.password, request.state.request_id)
    settings = get_settings()
    response.set_cookie(
        settings.session_cookie_name,
        token,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return _me(user)


@router.post("/auth/logout", status_code=204)
def logout(
    request: Request,
    response: Response,
    cur: Current = Depends(require(Action.AUTH_LOGOUT)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> None:
    auth.logout(db, audit, cur.user, cur.session, request.state.request_id)
    response.delete_cookie(get_settings().session_cookie_name, path="/")


@router.get("/me")
def me(cur: Current = Depends(require(Action.ME_READ))) -> Me:
    return _me(cur.user)


@router.post("/me/password", status_code=204)
def change_password(
    body: PasswordChange,
    request: Request,
    cur: Current = Depends(require(Action.ME_PASSWORD_CHANGE)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> None:
    UserService(db, audit, cur.user, request.state.request_id).change_own_password(
        cur.session.id, body.current_password, body.new_password
    )
    db.commit()
