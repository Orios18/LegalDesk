"""US5: the seed is idempotent and fictional (T058, FR-029)."""

from sqlalchemy import select

from app.modules.users.models import Role, User
from app.seed import seed_users
from tests.conftest import audit_rows


def test_seed_twice_gives_three_users_and_three_entries(db, client):
    assert seed_users() == ["partner", "admin", "lawyer"]
    assert seed_users() == []
    users = {u.username: u for u in db.scalars(select(User))}
    assert set(users) == {"partner", "admin", "lawyer"}
    assert users["partner"].role == Role.MANAGING_PARTNER
    assert users["admin"].role == Role.ADMIN
    assert users["lawyer"].role == Role.LAWYER
    assert {u.full_name for u in users.values()} == {"דנה לוי", "יוסי מזרחי", "מיכל אברהם"}

    entries = audit_rows("user.create")
    assert len(entries) == 3
    assert all(e.actor_user_id is None and e.details["source"] == "seed" for e in entries)


def test_seed_users_can_sign_in(client):
    from app.config import get_settings

    seed_users()
    s = get_settings()
    for username, pw in [
        ("partner", s.seed_password_partner),
        ("admin", s.seed_password_admin),
        ("lawyer", s.seed_password_lawyer),
    ]:
        r = client.post("/api/auth/login", json={"username": username, "password": pw})
        assert r.status_code == 200, username
