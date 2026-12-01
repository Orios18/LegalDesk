"""US2: user management through the API (T036)."""

from app.modules.users.models import Role
from tests.conftest import PASSWORD, audit_rows

NEW_PW = "a-brand-new-password"


def _create(c, username="test.lawyer", role="lawyer", full_name="עורכת דין חדשה"):
    return c.post(
        "/api/users",
        json={"full_name": full_name, "username": username, "password": NEW_PW, "role": role},
    )


def test_admin_creates_lawyer_who_can_then_sign_in(login, make_user, client):
    admin = make_user(Role.ADMIN)
    c = login(admin)
    r = _create(c)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["role"] == "lawyer" and body["status"] == "active" and body["version"] == 1
    assert "password" not in r.text and "hash" not in r.text
    r = client.post("/api/auth/login", json={"username": "test.lawyer", "password": NEW_PW})
    assert r.status_code == 200

    [entry] = audit_rows("user.create")
    assert entry.actor_user_id == admin.id and entry.target_id == str(body["id"])
    assert entry.details["after"]["username"] == "test.lawyer"
    assert "password" not in str(entry.details)


def test_username_taken_ignores_case(login, make_user):
    c = login(make_user(Role.ADMIN))
    make_user(username="Dana.L")
    r = _create(c, username="dana.l")
    assert r.status_code == 409 and r.json()["code"] == "username_taken"


def test_validation_of_name_username_and_password(login, make_user):
    c = login(make_user(Role.ADMIN))
    assert _create(c, username="no spaces!").status_code == 422
    assert _create(c, username="ab").status_code == 422
    assert _create(c, full_name="א").status_code == 422
    r = c.post(
        "/api/users",
        json={"full_name": "שם תקין", "username": "ok.user", "password": "short", "role": "lawyer"},
    )
    assert r.status_code == 422 and r.json()["code"] == "validation_error"


def test_admin_cannot_create_a_partner(login, make_user):
    c = login(make_user(Role.ADMIN))
    r = _create(c, role="managing_partner")
    assert r.status_code == 403
    [denied] = audit_rows("access.denied")
    assert denied.details == {"action": "user.create", "reason": "partner_only"}


def test_partner_grants_partner_role(login, make_user):
    partner, lawyer = make_user(Role.MANAGING_PARTNER), make_user()
    c = login(partner)
    r = c.post(f"/api/users/{lawyer.id}/role", json={"version": 1, "role": "managing_partner"})
    assert r.status_code == 200 and r.json()["role"] == "managing_partner"
    [entry] = audit_rows("user.role_change")
    assert entry.details == {"from": "lawyer", "to": "managing_partner"}


def test_update_name_and_username_with_before_after(login, make_user):
    admin, lawyer = make_user(Role.ADMIN), make_user(full_name="שם ישן")
    c = login(admin)
    r = c.patch(f"/api/users/{lawyer.id}", json={"version": 1, "full_name": "שם חדש"})
    assert r.status_code == 200 and r.json()["version"] == 2
    [entry] = audit_rows("user.update")
    assert entry.details == {"before": {"full_name": "שם ישן"}, "after": {"full_name": "שם חדש"}}


def test_stale_version_is_refused(login, make_user):
    admin, lawyer = make_user(Role.ADMIN), make_user()
    c = login(admin)
    assert (
        c.patch(f"/api/users/{lawyer.id}", json={"version": 1, "full_name": "ראשון"}).status_code
        == 200
    )
    r = c.patch(f"/api/users/{lawyer.id}", json={"version": 1, "full_name": "שני"})
    assert r.status_code == 409 and r.json()["code"] == "stale_version"
    assert len(audit_rows("user.update")) == 1


def test_disable_signs_the_user_out_on_their_next_request(login, make_user):
    admin, lawyer = make_user(Role.ADMIN), make_user()
    lawyer_client = login(lawyer)
    assert lawyer_client.get("/api/me").status_code == 200
    r = login(admin).post(f"/api/users/{lawyer.id}/disable", json={"version": 1})
    assert r.status_code == 200 and r.json()["status"] == "disabled"
    assert lawyer_client.get("/api/me").status_code == 401
    assert len(audit_rows("user.disable")) == 1


def test_enable_lets_the_user_sign_in_again(login, make_user, client):
    admin, lawyer = make_user(Role.ADMIN), make_user()
    c = login(admin)
    c.post(f"/api/users/{lawyer.id}/disable", json={"version": 1})
    r = c.post(f"/api/users/{lawyer.id}/enable", json={"version": 2})
    assert r.status_code == 200 and r.json()["status"] == "active"
    r = client.post("/api/auth/login", json={"username": lawyer.username, "password": PASSWORD})
    assert r.status_code == 200
    assert len(audit_rows("user.enable")) == 1


def test_role_change_applies_on_the_next_request(login, make_user):
    """FR-008: no fresh sign-in needed."""
    partner, admin = make_user(Role.MANAGING_PARTNER), make_user(Role.ADMIN)
    admin_client = login(admin)
    assert admin_client.get("/api/users").status_code == 200
    login(partner).post(f"/api/users/{admin.id}/role", json={"version": 1, "role": "lawyer"})
    assert admin_client.get("/api/users").status_code == 403


def test_reset_password_revokes_sessions(login, make_user, client):
    admin, lawyer = make_user(Role.ADMIN), make_user()
    lawyer_client = login(lawyer)
    r = login(admin).post(f"/api/users/{lawyer.id}/password", json={"new_password": NEW_PW})
    assert r.status_code == 204
    assert lawyer_client.get("/api/me").status_code == 401
    r = client.post("/api/auth/login", json={"username": lawyer.username, "password": NEW_PW})
    assert r.status_code == 200
    [entry] = audit_rows("user.password_reset")
    assert "password" not in str(entry.details)


def test_admin_cannot_reset_own_password_through_admin_route(login, make_user):
    admin = make_user(Role.ADMIN)
    r = login(admin).post(f"/api/users/{admin.id}/password", json={"new_password": NEW_PW})
    assert r.status_code == 403


def test_cannot_disable_yourself(login, make_user):
    admin = make_user(Role.ADMIN)
    r = login(admin).post(f"/api/users/{admin.id}/disable", json={"version": 1})
    assert r.status_code == 403


def test_last_partner_cannot_disable_or_demote_themselves(login, make_user):
    partner = make_user(Role.MANAGING_PARTNER)
    c = login(partner)
    assert c.post(f"/api/users/{partner.id}/disable", json={"version": 1}).status_code == 403
    r = c.post(f"/api/users/{partner.id}/role", json={"version": 1, "role": "admin"})
    assert r.status_code == 403


def test_there_is_no_delete_route(login, make_user):
    admin, lawyer = make_user(Role.ADMIN), make_user()
    assert login(admin).delete(f"/api/users/{lawyer.id}").status_code == 405


def test_unknown_user_is_404_for_admin_and_403_for_lawyer(login, make_user):
    assert login(make_user(Role.ADMIN)).get("/api/users/999999").status_code == 404
    assert login(make_user()).get("/api/users/999999").status_code == 403


def test_list_filters(login, make_user):
    admin = make_user(Role.ADMIN)
    make_user(Role.LAWYER)
    make_user(Role.LAWYER)
    c = login(admin)
    assert len(c.get("/api/users?role=lawyer").json()) == 2
    assert len(c.get("/api/users").json()) == 3
