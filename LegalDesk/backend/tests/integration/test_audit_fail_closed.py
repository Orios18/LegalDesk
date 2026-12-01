"""US3 / I5: if the audit entry cannot be written, the action does not happen (T047, SC-004)."""

import pytest
from sqlalchemy import select

from app.modules.audit.service import AuditWriter, get_audit_writer
from app.modules.auth.models import UserSession
from app.modules.users.models import Role, User
from tests.conftest import PASSWORD, audit_rows


class BrokenAuditWriter(AuditWriter):
    def record(self, db, **kwargs):  # noqa: ANN001, ANN003
        raise RuntimeError("audit storage unavailable")


@pytest.fixture
def broken(app):  # noqa: ANN001
    """Breaks only the in-transaction writer used by actions (denials still get recorded)."""

    def _apply():
        app.dependency_overrides[get_audit_writer] = lambda: BrokenAuditWriter()

    yield _apply
    app.dependency_overrides.clear()


def _user(db, user_id) -> User:
    db.expire_all()
    return db.get(User, user_id)


def test_create_user(login, make_user, broken, db):
    c = login(make_user(Role.ADMIN))
    broken()
    r = c.post(
        "/api/users",
        json={
            "full_name": "לא ייווצר",
            "username": "ghost.u",
            "password": "x" * 12,
            "role": "lawyer",
        },
    )
    assert r.status_code == 500 and r.json()["code"] == "internal_error"
    assert db.scalar(select(User).where(User.username == "ghost.u")) is None


def test_role_change(login, make_user, broken, db):
    admin, lawyer = make_user(Role.ADMIN), make_user()
    c = login(admin)
    broken()
    r = c.post(f"/api/users/{lawyer.id}/role", json={"version": 1, "role": "admin"})
    assert r.status_code == 500
    u = _user(db, lawyer.id)
    assert u.role == Role.LAWYER and u.version == 1


def test_disable(login, make_user, broken, db):
    admin, lawyer = make_user(Role.ADMIN), make_user()
    lawyer_client = login(lawyer)
    c = login(admin)
    broken()
    assert c.post(f"/api/users/{lawyer.id}/disable", json={"version": 1}).status_code == 500
    assert _user(db, lawyer.id).is_active
    assert lawyer_client.get("/api/me").status_code == 200  # sessions not revoked either


def test_password_reset(login, make_user, broken, db):
    from app.modules.auth.passwords import verify_password

    admin, lawyer = make_user(Role.ADMIN), make_user()
    c = login(admin)
    broken()
    r = c.post(f"/api/users/{lawyer.id}/password", json={"new_password": "y" * 12})
    assert r.status_code == 500
    assert verify_password(_user(db, lawyer.id).password_hash, PASSWORD)  # unchanged


def test_logout(login, make_user, broken, db):
    user = make_user()
    c = login(user)
    broken()
    assert c.post("/api/auth/logout").status_code == 500
    db.expire_all()
    sessions = db.scalars(select(UserSession).where(UserSession.user_id == user.id)).all()
    assert all(s.revoked_at is None for s in sessions)


def test_login_success_is_not_granted_without_its_audit_entry(make_user, broken, client, db):
    user = make_user()
    broken()
    r = client.post("/api/auth/login", json={"username": user.username, "password": PASSWORD})
    assert r.status_code == 500
    assert "set-cookie" not in r.headers
    assert db.scalars(select(UserSession).where(UserSession.user_id == user.id)).all() == []
    assert audit_rows("auth.login_success") == []
