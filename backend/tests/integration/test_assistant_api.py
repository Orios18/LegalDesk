"""/api/assistant (contracts/api.md) per role, validation, errors and audit (T028)."""

import pytest

from app.config import get_settings
from app.modules.assistant.llm import FakeWriter, RawAnswer, RawPart, WriterError
from app.modules.users.models import Role
from tests.conftest import audit_rows

MEETING = {
    "case_id": "A-101",
    "status": "scheduled",
    "start": "2030-05-12T10:00:00+03:00",
    "timezone": "Asia/Jerusalem",
    "display": "12.05.2030 10:00 (שעון ישראל)",
    "source": "mcp:get_next_meeting",
}
GOOD = RawAnswer(
    parts=[
        RawPart(
            text="45 ימים",
            source_kind="passage",
            passage_id="A-101-addendum#p1-s2",
            quote="תקופת ההודעה המוקדמת תהיה 45 ימים",
        )
    ],
    not_found=[],
)
CASE_Q = {"scope": {"kind": "case", "case_id": "A-101"}, "question": "מה תקופת ההודעה המוקדמת?"}
PUBLIC_Q = {"scope": {"kind": "public"}, "question": "מה אורך ההודעה המוקדמת לעובד במשכורת?"}


@pytest.fixture
def writer(app):
    w = FakeWriter(GOOD)
    app.state.answer_writer = w
    app.state.meeting_lookup = lambda case_id: dict(MEETING, case_id=case_id)
    return w


@pytest.fixture
def as_role(make_user, login):
    def _as(role, username=None):
        return login(make_user(role, username=username))

    return _as


def test_scopes_per_role(as_role, writer):
    lawyer = as_role(Role.LAWYER, "lawyer").get("/api/assistant/scopes").json()
    assert [c["case_id"] for c in lawyer["cases"]] == ["A-101", "B-202"] and lawyer["public"]
    assert lawyer["enabled"] is True
    other = as_role(Role.LAWYER, "someone.else").get("/api/assistant/scopes").json()
    assert other["cases"] == []
    admin = as_role(Role.ADMIN).get("/api/assistant/scopes").json()
    assert admin["cases"] == [] and admin["public"]
    partner = as_role(Role.MANAGING_PARTNER).get("/api/assistant/scopes").json()
    assert len(partner["cases"]) == 2


def test_lawyer_asks_assigned_case(as_role, writer):
    r = as_role(Role.LAWYER, "lawyer").post("/api/assistant/ask", json=CASE_Q)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["parts"][0]["verified"] and body["meeting"]["status"] == "scheduled"
    assert body["model"] == "fake-writer" and body["scope"] == CASE_Q["scope"]
    (entry,) = audit_rows("assistant.ask")
    assert entry.outcome == "success" and entry.details["total_parts"] == 1
    assert entry.details["retrieved"] == len(body["retrieved"])
    assert "question" not in entry.details


def test_unassigned_lawyer_and_admin_are_denied_and_audited(as_role, writer):
    assert (
        as_role(Role.LAWYER, "someone.else").post("/api/assistant/ask", json=CASE_Q).status_code
        == 403
    )
    assert as_role(Role.ADMIN).post("/api/assistant/ask", json=CASE_Q).status_code == 403
    denied = audit_rows("access.denied")
    assert len(denied) == 2 and all(
        e.target_type == "case" and e.target_id == "A-101" for e in denied
    )
    assert writer.requests == []  # nothing reached the model


@pytest.mark.parametrize("role", list(Role))
def test_everyone_may_ask_public(as_role, writer, role):
    writer.answer = RawAnswer(parts=[], not_found=["לא נמצא"])
    r = as_role(role).post("/api/assistant/ask", json=PUBLIC_Q)
    assert r.status_code == 200, r.text and r.json()["meeting"] is None


@pytest.mark.parametrize("question", ["", "   ", "א" * 1001])
def test_bad_question_is_422(as_role, writer, question):
    r = as_role(Role.LAWYER, "lawyer").post(
        "/api/assistant/ask", json={**CASE_Q, "question": question}
    )
    assert r.status_code == 422 and r.json()["code"] == "validation_error"


@pytest.mark.parametrize(
    "scope", [{"kind": "case"}, {"kind": "other"}, {"kind": "case", "case_id": "a101"}]
)
def test_bad_scope_is_422(as_role, writer, scope):
    r = as_role(Role.LAWYER, "lawyer").post("/api/assistant/ask", json={**CASE_Q, "scope": scope})
    assert r.status_code == 422


def test_unknown_case_is_404(as_role, writer):
    q = {**CASE_Q, "scope": {"kind": "case", "case_id": "Z-999"}}
    r = as_role(Role.MANAGING_PARTNER).post("/api/assistant/ask", json=q)
    assert r.status_code == 404 and r.json()["code"] == "case_not_found"


def test_disabled_is_503(as_role, app, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "anthropic_api_key", "")
    app.state.meeting_lookup = lambda case_id: MEETING
    c = as_role(Role.LAWYER, "lawyer")
    assert c.get("/api/assistant/scopes").json()["enabled"] is False
    r = c.post("/api/assistant/ask", json=CASE_Q)
    assert r.status_code == 503 and r.json()["code"] == "assistant_disabled"


def test_writer_error_is_502_and_audited_as_failure(as_role, writer):
    writer.error = WriterError("timeout")
    r = as_role(Role.LAWYER, "lawyer").post("/api/assistant/ask", json=CASE_Q)
    assert r.status_code == 502 and r.json()["code"] == "assistant_failed"
    (entry,) = audit_rows("assistant.ask")
    assert entry.outcome == "failure" and entry.target_id == "A-101"


def test_empty_output_is_502(as_role, writer):
    writer.answer = RawAnswer(parts=[], not_found=[])
    r = as_role(Role.LAWYER, "lawyer").post("/api/assistant/ask", json=CASE_Q)
    assert r.status_code == 502


def test_signed_out_is_401(client, writer):
    assert client.post("/api/assistant/ask", json=CASE_Q).status_code == 401
