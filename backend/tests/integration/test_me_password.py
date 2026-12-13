"""US2: change own password (T038, FR-015)."""

from tests.conftest import PASSWORD, audit_rows

NEW_PW = "my-new-password-123"


def test_wrong_current_password_is_400_and_not_an_access_denial(login, make_user):
    user = make_user()
    r = login(user).post(
        "/api/me/password", json={"current_password": "not-it-at-all", "new_password": NEW_PW}
    )
    assert r.status_code == 400 and r.json()["code"] == "invalid_current_password"
    assert audit_rows("access.denied") == []
    assert audit_rows("user.password_change") == []


def test_change_keeps_this_session_and_revokes_others(login, make_user, client):
    user = make_user()
    here, elsewhere = login(user), login(user)
    r = here.post("/api/me/password", json={"current_password": PASSWORD, "new_password": NEW_PW})
    assert r.status_code == 204
    assert here.get("/api/me").status_code == 200
    assert elsewhere.get("/api/me").status_code == 401
    r = client.post("/api/auth/login", json={"username": user.username, "password": NEW_PW})
    assert r.status_code == 200
    [entry] = audit_rows("user.password_change")
    assert entry.actor_user_id == user.id and "password" not in str(entry.details)


def test_new_password_must_meet_policy(login, make_user):
    r = login(make_user()).post(
        "/api/me/password", json={"current_password": PASSWORD, "new_password": "short"}
    )
    assert r.status_code == 422
