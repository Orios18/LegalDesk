"""/api/cases (US6; contracts/api.md, contracts/access-matrix.md)."""

import pytest

from app.modules.users.models import Role
from tests.conftest import audit_rows

MEETING = {
    "case_id": "A-101",
    "status": "scheduled",
    "display": "12.05.2030 10:00 (שעון ישראל)",
    "source": "mcp:get_next_meeting",
}


@pytest.fixture(autouse=True)
def fake_meetings(app):
    app.state.meeting_lookup = lambda case_id: dict(MEETING, case_id=case_id)


@pytest.fixture
def as_role(make_user, login):
    def _as(role, username=None, full_name="משתמש בדיקה"):
        return login(make_user(role, username=username, full_name=full_name))

    return _as


def test_lawyer_lists_assigned_cases_with_names(as_role):
    body = as_role(Role.LAWYER, "lawyer", "שי חדד").get("/api/cases").json()
    assert [c["case_id"] for c in body] == ["A-101", "B-202"]
    assert body[0]["assigned_lawyers"] == ["שי חדד"]
    assert body[0]["documents"] == 3 and body[1]["documents"] == 1


def test_partner_lists_all_and_unassigned_lawyer_none(as_role):
    assert len(as_role(Role.MANAGING_PARTNER).get("/api/cases").json()) == 2
    assert as_role(Role.LAWYER, "someone.else").get("/api/cases").json() == []


def test_admin_has_no_case_access(as_role):
    admin = as_role(Role.ADMIN)
    assert admin.get("/api/cases").status_code == 403
    assert admin.get("/api/cases/A-101").status_code == 403


def test_a101_detail_shows_documents_standing_and_meeting(as_role):
    r = as_role(Role.LAWYER, "lawyer").get("/api/cases/A-101")
    assert r.status_code == 200, r.text
    body = r.json()
    assert [d["type"] for d in body["documents"]] == ["contract", "addendum", "draft"]
    sections = {s["passage_id"]: s for d in body["documents"] for s in d["sections"]}
    assert sections["A-101-contract#p2-s4"]["standing"] == "superseded"
    assert sections["A-101-contract#p2-s4"]["superseded_by"] == "A-101-addendum#p1-s2"
    assert sections["A-101-addendum#p1-s2"]["standing"] == "governing"
    draft = next(d for d in body["documents"] if d["type"] == "draft")
    assert draft["signature_status"] == "unsigned"
    assert all(s["standing"] == "not_binding" for s in draft["sections"])
    contract = body["documents"][0]
    assert [(s["page"], s["section"]) for s in contract["sections"]] == [
        (1, "1"),
        (1, "2"),
        (2, "3"),
        (2, "4"),
        (2, "5"),
        (2, "6"),
    ]
    assert body["meeting"]["display"] == "12.05.2030 10:00 (שעון ישראל)"


def test_unassigned_lawyer_is_denied_and_audited(as_role):
    assert as_role(Role.LAWYER, "someone.else").get("/api/cases/A-101").status_code == 403
    (entry,) = audit_rows("access.denied")
    assert entry.target_type == "case" and entry.target_id == "A-101"
    assert entry.details == {"action": "case.read", "reason": "not_assigned"}


def test_unknown_and_malformed_case(as_role):
    partner = as_role(Role.MANAGING_PARTNER)
    assert partner.get("/api/cases/Z-999").json()["code"] == "case_not_found"
    assert partner.get("/api/cases/a101").status_code == 422
