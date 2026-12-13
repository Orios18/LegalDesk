"""Target rules T1–T3 (contracts/access-matrix.md). Checked after the matrix allows an action.

Each rule returns a denial reason, or None when it does not object.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules import cases_registry
from app.modules.access.matrix import Action, Scope
from app.modules.users.models import Role, User, UserStatus

USER_WRITE_ACTIONS = {
    Action.USER_CREATE,
    Action.USER_UPDATE,
    Action.USER_ROLE_CHANGE,
    Action.USER_DISABLE,
    Action.USER_ENABLE,
    Action.USER_PASSWORD_RESET,
}
NOT_SELF_ACTIONS = {Action.USER_ROLE_CHANGE, Action.USER_DISABLE, Action.USER_PASSWORD_RESET}


def t1_not_self(actor: User, action: Action, target: User | None) -> str | None:
    if action in NOT_SELF_ACTIONS and target is not None and target.id == actor.id:
        return "not_self"
    return None


def t2_partner_only(
    actor: User, action: Action, target: User | None, new_role: Role | None
) -> str | None:
    if action not in USER_WRITE_ACTIONS or actor.role == Role.MANAGING_PARTNER:
        return None
    if target is not None and target.role == Role.MANAGING_PARTNER:
        return "partner_only"
    if new_role == Role.MANAGING_PARTNER:
        return "partner_only"
    return None


def t3_last_partner(
    db: Session | None, action: Action, target: User | None, new_role: Role | None
) -> str | None:
    if target is None or target.role != Role.MANAGING_PARTNER:
        return None
    removes_partner = action == Action.USER_DISABLE or (
        action == Action.USER_ROLE_CHANGE
        and new_role is not None
        and new_role != Role.MANAGING_PARTNER
    )
    if not removes_partner:
        return None
    if db is None:
        raise RuntimeError("T3 needs the request's database session")
    # Lock every active partner row, in id order, until the request commits (research R7).
    # NO KEY UPDATE still lets audit rows reference these users meanwhile.
    active_ids = db.scalars(
        select(User.id)
        .where(User.role == Role.MANAGING_PARTNER, User.status == UserStatus.ACTIVE)
        .order_by(User.id)
        .with_for_update(key_share=True)  # FOR NO KEY UPDATE
    ).all()
    if target.id in active_ids and len(active_ids) <= 1:
        return "last_partner"
    return None


# Actions whose resource is one case (feature 002). For those in CASE_REQUIRED a case id must be
# given; case.read without one is the case list, filtered per case by the caller.
CASE_ACTIONS = {Action.ASSISTANT_CASE_ASK, Action.CASE_READ}
CASE_REQUIRED = {Action.ASSISTANT_CASE_ASK}


def t4_assigned_case(actor: User, action: Action, scope: Scope, case_id: str | None) -> str | None:
    """I7: a lawyer (scope ``assigned_cases``) may act only on cases assigned to them in the mock
    case registry. Ids from the request are never proof of access on their own."""
    if action not in CASE_ACTIONS:
        return None
    if case_id is None:
        return "case_required" if action in CASE_REQUIRED else None
    if scope == Scope.ASSIGNED_CASES and not cases_registry.is_assigned(actor.username, case_id):
        return "not_assigned"
    return None
