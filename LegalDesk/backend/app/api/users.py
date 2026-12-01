"""/api/users (contracts/api.md). Thin: rules live in UserService and the Access module."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db import get_db
from app.modules.access.matrix import Action
from app.modules.audit.service import AuditWriter, get_audit_writer
from app.modules.auth.dependencies import Current, require
from app.modules.users.models import Role, UserStatus
from app.modules.users.schemas import (
    PasswordReset,
    RoleChange,
    UserCreate,
    UserOut,
    UserUpdate,
    VersionOnly,
)
from app.modules.users.service import UserService

router = APIRouter(prefix="/users")


def _svc(request: Request, cur: Current, db: Session, audit: AuditWriter) -> UserService:
    return UserService(db, audit, cur.user, request.state.request_id)


@router.get("")
def list_users(
    request: Request,
    status: UserStatus | None = None,
    role: Role | None = None,
    cur: Current = Depends(require(Action.USER_LIST)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> list[UserOut]:
    users = _svc(request, cur, db, audit).list(status, role)
    return [UserOut.model_validate(u) for u in users]


@router.get("/{user_id}")
def get_user(
    user_id: int,
    request: Request,
    cur: Current = Depends(require(Action.USER_READ)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> UserOut:
    return UserOut.model_validate(_svc(request, cur, db, audit).get(user_id))


@router.post("", status_code=201)
def create_user(
    body: UserCreate,
    request: Request,
    cur: Current = Depends(require(Action.USER_CREATE)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> UserOut:
    user = _svc(request, cur, db, audit).create(body)
    db.commit()
    return UserOut.model_validate(user)


@router.patch("/{user_id}")
def update_user(
    user_id: int,
    body: UserUpdate,
    request: Request,
    cur: Current = Depends(require(Action.USER_UPDATE)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> UserOut:
    user = _svc(request, cur, db, audit).update(
        user_id, body.version, body.full_name, body.username
    )
    db.commit()
    return UserOut.model_validate(user)


@router.post("/{user_id}/role")
def change_role(
    user_id: int,
    body: RoleChange,
    request: Request,
    cur: Current = Depends(require(Action.USER_ROLE_CHANGE)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> UserOut:
    user = _svc(request, cur, db, audit).change_role(user_id, body.version, body.role)
    db.commit()
    return UserOut.model_validate(user)


@router.post("/{user_id}/disable")
def disable_user(
    user_id: int,
    body: VersionOnly,
    request: Request,
    cur: Current = Depends(require(Action.USER_DISABLE)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> UserOut:
    user = _svc(request, cur, db, audit).disable(user_id, body.version)
    db.commit()
    return UserOut.model_validate(user)


@router.post("/{user_id}/enable")
def enable_user(
    user_id: int,
    body: VersionOnly,
    request: Request,
    cur: Current = Depends(require(Action.USER_ENABLE)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> UserOut:
    user = _svc(request, cur, db, audit).enable(user_id, body.version)
    db.commit()
    return UserOut.model_validate(user)


@router.post("/{user_id}/password", status_code=204)
def reset_password(
    user_id: int,
    body: PasswordReset,
    request: Request,
    cur: Current = Depends(require(Action.USER_PASSWORD_RESET)),
    db: Session = Depends(get_db),
    audit: AuditWriter = Depends(get_audit_writer),
) -> None:
    _svc(request, cur, db, audit).reset_password(user_id, body.new_password)
    db.commit()
