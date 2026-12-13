"""User management (US2, W7). Every write: Access check with the loaded target, optimistic
lock on ``version``, and one audit entry in the same transaction. Callers commit."""

import uuid
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.errors import InvalidCurrentPassword, NotFound, StaleVersion, UsernameTaken
from app.modules.access import service as access
from app.modules.access.matrix import Action
from app.modules.audit.service import AuditWriter
from app.modules.auth import passwords, sessions
from app.modules.users.models import Role, User, UserStatus
from app.modules.users.schemas import UserCreate


class UserService:
    def __init__(self, db: Session, audit: AuditWriter, actor: User, request_id: uuid.UUID):
        self.db, self.audit, self.actor, self.request_id = db, audit, actor, request_id

    # ------------------------------------------------------------------ reads

    def list(self, status: UserStatus | None = None, role: Role | None = None) -> list[User]:
        access.ensure(self.actor, Action.USER_LIST)
        stmt = select(User).order_by(User.full_name, User.id)
        if status is not None:
            stmt = stmt.where(User.status == status)
        if role is not None:
            stmt = stmt.where(User.role == role)
        return list(self.db.scalars(stmt))

    def get(self, user_id: int) -> User:
        return self._load(user_id, Action.USER_READ)

    def _load(self, user_id: int, action: Action) -> User:
        """Matrix check for ``action`` first, so a 404 never leaks to a caller without access."""
        access.ensure(self.actor, action)
        user = self.db.get(User, user_id)
        if user is None:
            raise NotFound()
        return user

    # ------------------------------------------------------------------ writes

    def create(self, data: UserCreate) -> User:
        access.ensure(self.actor, Action.USER_CREATE, db=self.db, new_role=data.role)
        self._check_username_free(data.username)
        user = User(
            full_name=data.full_name,
            username=data.username,
            password_hash=passwords.hash_password(data.password),
            role=data.role,
            status=UserStatus.ACTIVE,
        )
        self.db.add(user)
        self._flush_unique()
        self.db.refresh(user)
        self._audit("user.create", user, {"after": _public(user)})
        return user

    def update(
        self, user_id: int, version: int, full_name: str | None, username: str | None
    ) -> User:
        target = self._load(user_id, Action.USER_UPDATE)
        access.ensure(self.actor, Action.USER_UPDATE, target, db=self.db)
        changes: dict[str, Any] = {}
        if full_name is not None and full_name != target.full_name:
            changes["full_name"] = full_name
        if username is not None and username != target.username:
            if username.casefold() != target.username.casefold():
                self._check_username_free(username)
            changes["username"] = username
        before = _public(target)
        updated = self._versioned_update(target, version, changes)
        if changes:
            self._audit(
                "user.update",
                updated,
                {"before": {k: before[k] for k in changes}, "after": changes},
            )
        return updated

    def change_role(self, user_id: int, version: int, role: Role) -> User:
        target = self._load(user_id, Action.USER_ROLE_CHANGE)
        access.ensure(self.actor, Action.USER_ROLE_CHANGE, target, db=self.db, new_role=role)
        if role == target.role:
            self._check_version(target, version)
            return target
        old = target.role.value
        updated = self._versioned_update(target, version, {"role": role})
        self._audit("user.role_change", updated, {"from": old, "to": role.value})
        return updated

    def disable(self, user_id: int, version: int) -> User:
        target = self._load(user_id, Action.USER_DISABLE)
        access.ensure(self.actor, Action.USER_DISABLE, target, db=self.db)
        if target.status == UserStatus.DISABLED:
            self._check_version(target, version)
            return target
        updated = self._versioned_update(target, version, {"status": UserStatus.DISABLED})
        sessions.revoke_all_for_user(self.db, target.id)  # FR-007: signed out at once
        self._audit("user.disable", updated, {"from": "active", "to": "disabled"})
        return updated

    def enable(self, user_id: int, version: int) -> User:
        target = self._load(user_id, Action.USER_ENABLE)
        access.ensure(self.actor, Action.USER_ENABLE, target, db=self.db)
        if target.status == UserStatus.ACTIVE:
            self._check_version(target, version)
            return target
        updated = self._versioned_update(target, version, {"status": UserStatus.ACTIVE})
        self._audit("user.enable", updated, {"from": "disabled", "to": "active"})
        return updated

    def reset_password(self, user_id: int, new_password: str) -> None:
        target = self._load(user_id, Action.USER_PASSWORD_RESET)
        access.ensure(self.actor, Action.USER_PASSWORD_RESET, target, db=self.db)
        self._versioned_update(
            target, target.version, {"password_hash": passwords.hash_password(new_password)}
        )
        sessions.revoke_all_for_user(self.db, target.id)
        self._audit("user.password_reset", target, {})

    def change_own_password(
        self, current_session_id: int, current_password: str, new_password: str
    ) -> None:
        access.ensure(self.actor, Action.ME_PASSWORD_CHANGE)
        if not passwords.verify_password(self.actor.password_hash, current_password):
            raise InvalidCurrentPassword()
        self._versioned_update(
            self.actor,
            self.actor.version,
            {"password_hash": passwords.hash_password(new_password)},
        )
        sessions.revoke_all_for_user(self.db, self.actor.id, except_session_id=current_session_id)
        self._audit("user.password_change", self.actor, {})

    # ---------------------------------------------------------------- helpers

    def _versioned_update(self, target: User, version: int, values: dict[str, Any]) -> User:
        """UPDATE ג€¦ WHERE version = :v (research R7). Zero rows ג†’ stale."""
        if not values:
            self._check_version(target, version)
            return target
        result = self.db.execute(
            update(User)
            .where(User.id == target.id, User.version == version)
            .values(**values, version=User.version + 1, updated_at=func.now())
            .returning(User.id)
            .execution_options(synchronize_session=False)
        )
        if result.first() is None:
            raise StaleVersion()
        self._flush_unique()
        self.db.refresh(target)
        return target

    def _check_version(self, target: User, version: int) -> None:
        if target.version != version:
            raise StaleVersion()

    def _check_username_free(self, username: str) -> None:
        exists = self.db.scalar(
            select(User.id).where(func.lower(User.username) == username.casefold())
        )
        if exists is not None:
            raise UsernameTaken()

    def _flush_unique(self) -> None:
        try:
            self.db.flush()
        except IntegrityError as exc:  # two creates of the same username at once
            if "users_username_lower_key" in str(exc.orig):
                raise UsernameTaken() from exc
            raise

    def _audit(self, action: str, target: User, details: dict[str, Any]) -> None:
        self.audit.record(
            self.db,
            actor=self.actor,
            action=action,
            target_type="user",
            target_id=target.id,
            details=details,
            request_id=self.request_id,
        )


def _public(user: User) -> dict[str, Any]:
    return {
        "full_name": user.full_name,
        "username": user.username,
        "role": user.role.value if user.role else None,
        "status": user.status.value if user.status else None,
    }
