"""US3: every action in data-model.md writes exactly one correct entry (T048, SC-004, FR-022)."""

from app.modules.users.models import Role
from tests.conftest import PASSWORD, audit_rows, wipe

NEW_PW = "another-good-password"


def _only(action, **expected):
    rows = audit_rows(action)
    assert len(rows) == 1, f"{action}: {len(rows)} entries"
    entry = rows[0]
    for key, value in expected.items():
        assert getattr(entry, key) == value, (action, key, getattr(entry, key), value)
    assert not any("password" in str(k).lower() for k in entry.details)
    assert "argon2" not in str(entry.details).lower()
    return entry


def test_each_action_writes_exactly_one_entry(client, login, make_user):
    partner = make_user(Role.MANAGING_PARTNER)
    admin = make_user(Role.ADMIN)
    lawyer = make_user()

    # auth.login_failed / auth.login_rate_limited
    for _ in range(5):
        client.post("/api/auth/login", json={"username": "nobody.x", "password": "bad-pw-123"})
    client.post("/api/auth/login", json={"username": "nobody.x", "password": "bad-pw-123"})
    assert len(audit_rows("auth.login_failed")) == 5
    _only("auth.login_rate_limited", actor_user_id=None, outcome="denied")
    wipe()

    partner = make_user(Role.MANAGING_PARTNER, username="p.cov")
    admin = make_user(Role.ADMIN, username="a.cov")
    lawyer = make_user(username="l.cov")

    a = login(admin)
    _only("auth.login_success", actor_user_id=admin.id, outcome="success")

    r = a.post(
        "/api/users",
        json={"full_name": "חדש", "username": "n.cov", "password": NEW_PW, "role": "lawyer"},
    )
    new_id = r.json()["id"]
    _only("user.create", actor_user_id=admin.id, target_type="user", target_id=str(new_id))

    a.patch(f"/api/users/{new_id}", json={"version": 1, "full_name": "חדש מאוד"})
    _only("user.update", actor_user_id=admin.id, target_id=str(new_id))

    a.post(f"/api/users/{new_id}/role", json={"version": 2, "role": "admin"})
    _only("user.role_change", actor_user_id=admin.id, target_id=str(new_id))

    a.post(f"/api/users/{new_id}/disable", json={"version": 3})
    _only("user.disable", actor_user_id=admin.id, target_id=str(new_id))

    a.post(f"/api/users/{new_id}/enable", json={"version": 4})
    _only("user.enable", actor_user_id=admin.id, target_id=str(new_id))

    a.post(f"/api/users/{lawyer.id}/password", json={"new_password": NEW_PW})
    _only("user.password_reset", actor_user_id=admin.id, target_id=str(lawyer.id))

    a.post("/api/me/password", json={"current_password": PASSWORD, "new_password": NEW_PW})
    _only("user.password_change", actor_user_id=admin.id, target_id=str(admin.id))

    a.get("/api/audit")  # admin may not read the audit log
    _only("access.denied", actor_user_id=admin.id, outcome="denied")

    a.post("/api/auth/logout")
    _only("auth.logout", actor_user_id=admin.id)

    # One failed sign-in on a real account: no actor, account in target.
    client.post("/api/auth/login", json={"username": partner.username, "password": "bad-pw-123"})
    e = _only("auth.login_failed", actor_user_id=None, target_id=str(partner.id))
    assert e.attempted_username == partner.username


def test_reads_are_not_audited(login, make_user):
    admin = make_user(Role.ADMIN)
    c = login(admin)
    before = len(audit_rows())
    c.get("/api/users")
    c.get("/api/me")
    assert len(audit_rows()) == before
