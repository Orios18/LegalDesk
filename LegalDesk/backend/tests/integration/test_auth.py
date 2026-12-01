"""US1: sign in and sign out (T023)."""

from app.modules.users.models import Role, UserStatus
from tests.conftest import PASSWORD, audit_rows, owner_sql


def test_login_success_sets_safe_cookie_and_returns_me(client, make_user):
    user = make_user(Role.ADMIN, full_name="יוסי מזרחי")
    r = client.post("/api/auth/login", json={"username": user.username, "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["full_name"] == "יוסי מזרחי"
    assert body["role"] == "admin"
    assert "user.create" in body["permissions"]
    cookie = r.headers["set-cookie"].lower()
    assert "ld_session=" in cookie and "httponly" in cookie and "samesite=lax" in cookie
    [entry] = audit_rows("auth.login_success")
    assert entry.actor_user_id == user.id and entry.outcome == "success"


def test_login_is_case_insensitive_on_username(client, make_user):
    make_user(username="Michal.A")
    r = client.post("/api/auth/login", json={"username": "michal.a", "password": PASSWORD})
    assert r.status_code == 200


def test_wrong_password_unknown_user_and_disabled_user_look_the_same(client, make_user):
    active = make_user()
    disabled = make_user(status=UserStatus.DISABLED)
    responses = [
        client.post(
            "/api/auth/login", json={"username": active.username, "password": "wrong-pw-xx"}
        ),
        client.post("/api/auth/login", json={"username": "nobody.here", "password": PASSWORD}),
        client.post("/api/auth/login", json={"username": disabled.username, "password": PASSWORD}),
    ]
    assert {r.status_code for r in responses} == {401}
    assert len({r.text for r in responses}) == 1
    assert responses[0].json()["code"] == "invalid_credentials"

    failed = audit_rows("auth.login_failed")
    assert [e.details["reason"] for e in failed] == [
        "bad_password",
        "unknown_user",
        "user_disabled",
    ]
    # The caller was not authenticated: no actor, the account goes in target/attempted_username.
    assert all(e.actor_user_id is None for e in failed)
    assert failed[0].target_id == str(active.id)
    assert failed[1].target_id is None and failed[1].attempted_username == "nobody.here"


def test_logout_revokes_the_session(login, make_user):
    user = make_user()
    c = login(user)
    assert c.get("/api/me").status_code == 200
    assert c.post("/api/auth/logout").status_code == 204
    # Re-send the old cookie explicitly: the server must refuse it.
    assert c.get("/api/me").status_code == 401
    [entry] = audit_rows("auth.logout")
    assert entry.actor_user_id == user.id


def test_old_cookie_is_refused_after_logout_even_if_replayed(app, login, make_user):
    from fastapi.testclient import TestClient

    from tests.conftest import ORIGIN

    user = make_user()
    c = login(user)
    token = c.cookies.get("ld_session")
    c.post("/api/auth/logout")
    replay = TestClient(app, headers={"Origin": ORIGIN}, cookies={"ld_session": token})
    assert replay.get("/api/me").status_code == 401


def test_idle_session_expires(login, make_user):
    user = make_user()
    c = login(user)
    owner_sql("UPDATE sessions SET last_seen_at = now() - interval '9 hours'")
    r = c.get("/api/me")
    assert r.status_code == 401
    assert r.json()["code"] == "not_authenticated"


def test_me_without_cookie_is_401(client):
    assert client.get("/api/me").status_code == 401


def test_state_change_without_our_origin_is_refused(app, make_user):
    from fastapi.testclient import TestClient

    user = make_user()
    evil = TestClient(app, headers={"Origin": "https://evil.example"})
    r = evil.post("/api/auth/login", json={"username": user.username, "password": PASSWORD})
    assert r.status_code == 403 and r.json()["code"] == "bad_origin"
    no_origin = TestClient(app)
    r = no_origin.post("/api/auth/login", json={"username": user.username, "password": PASSWORD})
    assert r.status_code == 403
