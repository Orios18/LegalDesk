"""The role matrix: the contract in specs/001-foundation/contracts/access-matrix.md.

Anything not listed here is denied. Change this only together with the contract.
"""

import enum

from app.modules.users.models import Role


class Action(enum.StrEnum):
    # Enforced in feature 001
    AUTH_LOGOUT = "auth.logout"
    ME_READ = "me.read"
    ME_PASSWORD_CHANGE = "me.password_change"
    USER_LIST = "user.list"
    USER_READ = "user.read"
    USER_CREATE = "user.create"
    USER_UPDATE = "user.update"
    USER_ROLE_CHANGE = "user.role_change"
    USER_DISABLE = "user.disable"
    USER_ENABLE = "user.enable"
    USER_PASSWORD_RESET = "user.password_reset"
    AUDIT_READ = "audit.read"

    # Reserved for later features (rows exist now, enforced later)
    INTAKE_CREATE = "intake.create"
    PERSON_READ = "person.read"
    CONFLICT_RUN = "conflict.run"
    CONFLICT_DECIDE = "conflict.decide"
    CASE_OPEN = "case.open"
    CASE_ASSIGN = "case.assign"
    CASE_READ = "case.read"
    CASE_SEARCH = "case.search"
    CASE_CLOSE = "case.close"
    CASE_PARTY_ADD = "case.party_add"
    DOCUMENT_UPLOAD = "document.upload"
    DOCUMENT_READ = "document.read"
    AI_SUMMARY_REQUEST = "ai_summary.request"

    # Feature 002: Case Q&A Assistant (specs/002-case-qa-assistant/contracts/access-matrix.md)
    ASSISTANT_CASE_ASK = "assistant.case_ask"
    ASSISTANT_PUBLIC_ASK = "assistant.public_ask"


class Scope(enum.StrEnum):
    ALL = "all"
    ASSIGNED_CASES = "assigned_cases"  # I7: enforced by access rules.t4_assigned_case


P, AD, L = Role.MANAGING_PARTNER, Role.ADMIN, Role.LAWYER
ALL, ASSIGNED = Scope.ALL, Scope.ASSIGNED_CASES


def _everyone() -> dict[Role, Scope]:
    return {P: ALL, AD: ALL, L: ALL}


def _staff() -> dict[Role, Scope]:
    return {P: ALL, AD: ALL}


def _staff_and_assigned_lawyer() -> dict[Role, Scope]:
    return {P: ALL, AD: ALL, L: ASSIGNED}


MATRIX: dict[Action, dict[Role, Scope]] = {
    Action.AUTH_LOGOUT: _everyone(),
    Action.ME_READ: _everyone(),
    Action.ME_PASSWORD_CHANGE: _everyone(),
    Action.USER_LIST: _staff(),
    Action.USER_READ: _staff(),
    Action.USER_CREATE: _staff(),
    Action.USER_UPDATE: _staff(),
    Action.USER_ROLE_CHANGE: _staff(),
    Action.USER_DISABLE: _staff(),
    Action.USER_ENABLE: _staff(),
    Action.USER_PASSWORD_RESET: _staff(),
    Action.AUDIT_READ: {P: ALL},
    # Reserved
    Action.INTAKE_CREATE: _everyone(),
    Action.PERSON_READ: _everyone(),
    Action.CONFLICT_RUN: _everyone(),
    Action.CONFLICT_DECIDE: {P: ALL},
    Action.CASE_OPEN: _staff(),
    Action.CASE_ASSIGN: _staff(),
    # 002 delta (US6): no case access for the admin in this MVP, as for assistant.case_ask.
    Action.CASE_READ: {P: ALL, L: ASSIGNED},
    Action.CASE_SEARCH: _staff_and_assigned_lawyer(),
    Action.CASE_CLOSE: _staff(),
    Action.CASE_PARTY_ADD: _staff_and_assigned_lawyer(),
    Action.DOCUMENT_UPLOAD: _staff_and_assigned_lawyer(),
    Action.DOCUMENT_READ: _staff_and_assigned_lawyer(),
    Action.AI_SUMMARY_REQUEST: {P: ALL, L: ASSIGNED},
    # Feature 002
    Action.ASSISTANT_CASE_ASK: {P: ALL, L: ASSIGNED},
    Action.ASSISTANT_PUBLIC_ASK: _everyone(),
}


def scope_for(role: Role | str | None, action: Action | str) -> Scope | None:
    """Matrix lookup. None means deny (unknown action, unknown role, or not listed)."""
    try:
        return MATRIX[Action(action)][Role(role)]  # type: ignore[arg-type]
    except (KeyError, ValueError):
        return None


def permissions_for(role: Role) -> list[str]:
    return sorted(a.value for a, roles in MATRIX.items() if role in roles)
