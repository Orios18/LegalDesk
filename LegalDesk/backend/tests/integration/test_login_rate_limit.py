"""US1: sign-in rate limit (T024, FR-005, research R3)."""

from tests.conftest import PASSWORD, audit_rows, owner_sql


def _fail(client, username, n):
    for _ in range(n):
        r = client.post("/api/auth/login", json={"username": username, "password": "wrong-pw-xx"})
        assert r.status_code == 401


def test_sixth_attempt_refused_even_with_correct_password(client, make_user):
    user = make_user()
    _fail(client, user.username, 5)
    r = client.post("/api/auth/login", json={"username": user.username, "password": PASSWORD})
    assert r.status_code == 429
    assert r.json()["code"] == "rate_limited"
    [entry] = audit_rows("auth.login_rate_limited")
    assert entry.outcome == "denied" and entry.actor_user_id is None
    assert audit_rows("auth.login_success") == []


def test_unknown_usernames_count_too(client):
    _fail(client, "ghost.user", 5)
    r = client.post("/api/auth/login", json={"username": "ghost.user", "password": PASSWORD})
    assert r.status_code == 429


def test_username_case_does_not_reset_the_count(client, make_user):
    make_user(username="dana.l")
    _fail(client, "DANA.L", 3)
    _fail(client, "Dana.L", 2)
    r = client.post("/api/auth/login", json={"username": "dana.l", "password": PASSWORD})
    assert r.status_code == 429


def test_failures_older_than_the_window_are_ignored(client, make_user):
    user = make_user()
    _fail(client, user.username, 5)
    # Age the failures past the 15-minute window. The owner may not UPDATE audit rows
    # (append-only), so insert old rows instead of moving the new ones: start from scratch.
    from tests.conftest import wipe

    wipe()
    user = make_user(username=user.username)
    for _ in range(5):
        owner_sql(
            "INSERT INTO audit_entries (occurred_at, attempted_username, action, outcome, "
            "request_id) VALUES (now() - interval '16 minutes', :u, 'auth.login_failed', "
            "'failure', gen_random_uuid())",
            u=user.username,
        )
    r = client.post("/api/auth/login", json={"username": user.username, "password": PASSWORD})
    assert r.status_code == 200


def test_other_users_are_not_affected(client, make_user):
    a, b = make_user(), make_user()
    _fail(client, a.username, 5)
    r = client.post("/api/auth/login", json={"username": b.username, "password": PASSWORD})
    assert r.status_code == 200
