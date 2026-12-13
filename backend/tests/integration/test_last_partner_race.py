"""US2: two partners demote each other at the same moment → exactly one wins (T037, R7)."""

import threading

from app.modules.users.models import Role


def test_two_partners_demote_each_other_concurrently(login, make_user):
    a, b = make_user(Role.MANAGING_PARTNER), make_user(Role.MANAGING_PARTNER)
    ca, cb = login(a), login(b)
    barrier = threading.Barrier(2)
    results: dict[str, int] = {}

    def demote(name, client, target):
        barrier.wait()
        r = client.post(f"/api/users/{target.id}/role", json={"version": 1, "role": "admin"})
        results[name] = r.status_code

    threads = [
        threading.Thread(target=demote, args=("a", ca, b)),
        threading.Thread(target=demote, args=("b", cb, a)),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert sorted(results.values()) == [200, 403], results

    # Exactly one active partner is left.
    admin_view = ca if results["a"] == 200 else cb
    partners = admin_view.get("/api/users?role=managing_partner&status=active").json()
    assert len(partners) == 1
