"""US4: every route × every caller type matches the matrix (T054, SC-003).

Requests use harmless targets so "allowed" means "got past authorization": any status other
than 401/403 counts as allowed. Business errors (404, 409, 422) are fine here.
"""

import pytest

from app.modules.access.matrix import Action, scope_for
from app.modules.users.models import Role, UserStatus

# route → (method, path template, json body, matrix action)
ROUTES = [
    ("POST", "/api/auth/logout", None, Action.AUTH_LOGOUT),
    ("GET", "/api/me", None, Action.ME_READ),
    (
        "POST",
        "/api/me/password",
        {"current_password": "x", "new_password": "y" * 12},
        Action.ME_PASSWORD_CHANGE,
    ),
    ("GET", "/api/users", None, Action.USER_LIST),
    ("GET", "/api/users/{target}", None, Action.USER_READ),
    (
        "POST",
        "/api/users",
        {"full_name": "בדיקה", "username": "perm.{caller}", "password": "z" * 12, "role": "lawyer"},
        Action.USER_CREATE,
    ),
    ("PATCH", "/api/users/{target}", {"version": 99, "full_name": "בדיקה"}, Action.USER_UPDATE),
    ("POST", "/api/users/{target}/role", {"version": 99, "role": "admin"}, Action.USER_ROLE_CHANGE),
    ("POST", "/api/users/{target}/disable", {"version": 99}, Action.USER_DISABLE),
    ("POST", "/api/users/{target}/enable", {"version": 99}, Action.USER_ENABLE),
    (
        "POST",
        "/api/users/{target}/password",
        {"new_password": "w" * 12},
        Action.USER_PASSWORD_RESET,
    ),
    ("GET", "/api/audit", None, Action.AUDIT_READ),
    # 002: per-case checks are covered in test_assistant_access.py and test_cases_api.py
    ("GET", "/api/assistant/scopes", None, Action.ASSISTANT_PUBLIC_ASK),
    ("GET", "/api/cases", None, Action.CASE_READ),
]
CALLERS = ["managing_partner", "admin", "lawyer", "signed_out", "disabled"]


def _expected(caller: str, action: Action) -> str:
    if caller in ("signed_out", "disabled"):
        return "unauthenticated"
    return "allowed" if scope_for(Role(caller), action) else "forbidden"


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize(
    ("method", "path", "body", "action"), ROUTES, ids=[r[1] + " " + r[0] for r in ROUTES]
)
def test_route_matches_matrix(caller, method, path, body, action, login, make_user, client):
    target = make_user(Role.LAWYER)  # a lawyer target passes every target rule for staff
    if caller == "signed_out":
        c = client
    elif caller == "disabled":
        user = make_user(Role.ADMIN)
        c = login(user)
        from tests.conftest import owner_sql

        owner_sql(
            "UPDATE users SET status = :s WHERE id = :i", s=UserStatus.DISABLED.value, i=user.id
        )
    else:
        c = login(make_user(Role(caller)))

    url = path.format(target=target.id)
    payload = None
    if body is not None:
        payload = {
            k: (
                v.format(caller=caller.replace("_", ""))
                if isinstance(v, str) and "{caller}" in v
                else v
            )
            for k, v in body.items()
        }
    r = c.request(method, url, json=payload)

    got = {401: "unauthenticated", 403: "forbidden"}.get(r.status_code, "allowed")
    assert got == _expected(caller, action), (caller, method, url, r.status_code, r.text)
