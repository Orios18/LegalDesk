"""The single authorization decision point (constitution III): ``can`` and ``ensure``."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.errors import Forbidden
from app.modules.access import rules
from app.modules.access.matrix import Action, Scope, scope_for
from app.modules.users.models import Role, User


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str = "allowed"
    scope: Scope | None = None


def can(
    user: User | None,
    action: Action | str,
    target: User | None = None,
    *,
    db: Session | None = None,
    new_role: Role | None = None,
) -> Decision:
    if user is None:
        return Decision(False, "not_authenticated")
    if not user.is_active:
        return Decision(False, "user_disabled")
    try:
        action = Action(action)
    except ValueError:
        return Decision(False, "unknown_action")
    scope = scope_for(user.role, action)
    if scope is None:
        return Decision(False, "not_in_matrix")

    for reason in (
        rules.t1_not_self(user, action, target),
        rules.t2_partner_only(user, action, target, new_role),
        rules.t3_last_partner(db, action, target, new_role),
    ):
        if reason is not None:
            return Decision(False, reason)
    return Decision(True, scope=scope)


def ensure(
    user: User | None,
    action: Action | str,
    target: User | None = None,
    *,
    db: Session | None = None,
    new_role: Role | None = None,
) -> Decision:
    decision = can(user, action, target, db=db, new_role=new_role)
    if not decision.allowed:
        raise Forbidden(
            str(action),
            decision.reason,
            target_type="user" if target is not None else None,
            target_id=target.id if target is not None else None,
        )
    return decision
