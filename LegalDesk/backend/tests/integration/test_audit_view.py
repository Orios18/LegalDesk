"""US3: the partner's audit view (T049, FR-026)."""

from datetime import UTC, datetime, timedelta

from app.modules.users.models import Role
from tests.conftest import audit_rows, owner_sql


def test_partner_sees_newest_first_with_actor_names(login, make_user):
    partner = make_user(Role.MANAGING_PARTNER, full_name="דנה לוי")
    admin = make_user(Role.ADMIN, full_name="יוסי מזרחי")
    login(admin)
    c = login(partner)
    body = c.get("/api/audit").json()
    assert body["page"] == 1 and body["page_size"] == 50 and body["total"] == 2
    first, second = body["items"]
    assert first["actor"]["full_name"] == "דנה לוי"
    assert second["actor"]["full_name"] == "יוסי מזרחי"
    assert first["occurred_at"] >= second["occurred_at"]


def test_filters_by_actor_action_and_dates(login, make_user, client):
    partner, admin = make_user(Role.MANAGING_PARTNER), make_user(Role.ADMIN)
    login(admin)
    client.post("/api/auth/login", json={"username": "x.nobody", "password": "bad-pw-123"})
    c = login(partner)

    by_admin = c.get(f"/api/audit?actor_id={admin.id}").json()
    assert by_admin["total"] == 1 and by_admin["items"][0]["action"] == "auth.login_success"

    failed = c.get("/api/audit?action=auth.login_failed").json()
    assert failed["total"] == 1 and failed["items"][0]["actor"] is None

    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    r = c.get("/api/audit", params={"from": future})
    assert r.json()["total"] == 0


def test_pagination_50_per_page(login, make_user):
    partner = make_user(Role.MANAGING_PARTNER)
    owner_sql(
        "INSERT INTO audit_entries (attempted_username, action, outcome, request_id) "
        "SELECT 'bulk', 'auth.login_failed', 'failure', gen_random_uuid() "
        "FROM generate_series(1, 60)"
    )
    c = login(partner)
    p1 = c.get("/api/audit").json()
    p2 = c.get("/api/audit?page=2").json()
    assert p1["total"] == 61 and len(p1["items"]) == 50 and len(p2["items"]) == 11


def test_admin_and_lawyer_are_refused_and_it_is_recorded(login, make_user):
    for role in (Role.ADMIN, Role.LAWYER):
        user = make_user(role)
        r = login(user).get("/api/audit")
        assert r.status_code == 403
        denied = [e for e in audit_rows("access.denied") if e.actor_user_id == user.id]
        assert len(denied) == 1
        assert denied[0].details == {"action": "audit.read", "reason": "not_in_matrix"}
