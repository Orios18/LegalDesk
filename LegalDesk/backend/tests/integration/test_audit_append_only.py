"""US3 / I4: the audit log cannot be changed, even directly in the database (T046, SC-005)."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from app.modules.users.models import Role
from tests.conftest import SETTINGS, audit_rows


@pytest.fixture
def one_entry(login, make_user):
    login(make_user(Role.ADMIN))  # writes auth.login_success
    assert len(audit_rows()) == 1


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE audit_entries SET action = 'tampered'",
        "DELETE FROM audit_entries",
        "TRUNCATE audit_entries",
    ],
)
@pytest.mark.parametrize("role", ["app", "owner"])
def test_direct_changes_fail(one_entry, sql, role):
    url = SETTINGS.test_database_url if role == "app" else SETTINGS.test_database_owner_url
    engine = create_engine(url)
    try:
        with pytest.raises(DBAPIError) as err, engine.begin() as conn:
            conn.execute(text(sql))
        msg = str(err.value).lower()
        # app role: no privilege at all; owner: blocked by the append-only trigger
        assert "permission denied" in msg or "append-only" in msg
    finally:
        engine.dispose()
    [entry] = audit_rows()
    assert entry.action == "auth.login_success"


def test_app_role_cannot_delete_users_either():
    engine = create_engine(SETTINGS.test_database_url)
    try:
        with pytest.raises(DBAPIError, match="permission denied"), engine.begin() as conn:
            conn.execute(text("DELETE FROM users"))
    finally:
        engine.dispose()


def test_api_offers_no_audit_write_routes(login, make_user):
    c = login(make_user(Role.MANAGING_PARTNER))
    for method in ("post", "put", "patch", "delete"):
        r = getattr(c, method)("/api/audit")
        assert r.status_code == 405, method
