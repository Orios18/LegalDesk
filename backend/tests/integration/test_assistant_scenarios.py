"""The seven acceptance scenarios through the service, with the real index and the real MCP
server, and a scripted writer (no key needed). The real-model run is
``scripts/run_acceptance.py`` (test-results.md)."""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from app.case_system.client import BACKEND_DIR
from app.case_system.store import DEFAULT_MEETINGS
from app.config import get_settings
from app.modules.assistant import service
from app.modules.assistant.llm import FakeWriter, RawAnswer, RawPart, WriterRequest
from app.modules.assistant.meetings import MeetingLookup
from app.modules.audit.service import AuditWriter
from app.modules.kb.index import index_path
from app.modules.users.models import Role
from tests.conftest import audit_rows

COMBINED = "מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח?"
ADDENDUM = "A-101-addendum#p1-s2"
CONTRACT_S4 = "A-101-contract#p2-s4"
B202_S4 = "B-202-contract#p1-s4"


@pytest.fixture
def meetings_file(tmp_path: Path) -> Path:
    target = tmp_path / "meetings.json"
    shutil.copyfile(DEFAULT_MEETINGS, target)
    return target


@pytest.fixture
def lawyer(make_user):
    return make_user(Role.LAWYER, username="lawyer")


def _ask(db, user, scope, question, writer, meetings):
    answer = service.ask(
        db,
        user,
        scope,
        question,
        settings=get_settings(),
        writer=writer,
        meetings=meetings,
        audit=AuditWriter(),
    )
    db.commit()
    return answer


def _part(text, quote, passage_id=None, kind="passage"):
    return RawPart(text=text, source_kind=kind, passage_id=passage_id, quote=quote)


def _combined_writer(req: WriterRequest) -> RawAnswer:
    """Behaves like a careful model: quotes the governing passage and the meeting display."""
    governing = next(p for p in req.passages if p.standing == "governing" and "ימים" in p.text)
    days = re.search(r"(\d+) ימים", governing.text).group(1)
    parts = [
        _part(
            f"תקופת ההודעה המוקדמת היא {days} ימים.",
            f"תקופת ההודעה המוקדמת {'תהיה' if 'תהיה' in governing.text else 'היא'} {days} ימים",
            governing.passage_id,
        )
    ]
    not_found = []
    if req.meeting and req.meeting["status"] in ("scheduled", "none"):
        parts.append(
            _part(f"הפגישה: {req.meeting['display']}", req.meeting["display"], None, "meeting")
        )
    else:
        not_found.append("לא ניתן היה לאחזר את מועד הפגישה.")
    return RawAnswer(parts=parts, not_found=not_found)


def test_combined_a101(db, lawyer, meetings_file):
    """Acceptance test 1."""
    writer = FakeWriter(_combined_writer)
    answer = _ask(
        db,
        lawyer,
        service.AskScope("case", "A-101"),
        COMBINED,
        writer,
        MeetingLookup(meetings_file=meetings_file),
    )
    retrieved = {p["passage_id"]: p for p in answer["retrieved"]}
    assert retrieved[ADDENDUM]["standing"] == "governing"
    assert retrieved[CONTRACT_S4]["standing"] == "superseded"
    assert retrieved[CONTRACT_S4]["superseded_by"] == ADDENDUM
    doc_part, meeting_part = answer["parts"]
    assert doc_part["verified"] and doc_part["source"]["passage_id"] == ADDENDUM
    assert doc_part["source"]["page"] == 1 and doc_part["source"]["section"] == "2"
    assert "45" in doc_part["text"]
    assert meeting_part["verified"] and meeting_part["source"] == {
        "kind": "meeting",
        "tool": "get_next_meeting",
    }
    assert answer["meeting"]["display"] == "12.05.2030 10:00 (שעון ישראל)"
    assert answer["meeting"]["source"] == "mcp:get_next_meeting"
    for p in answer["retrieved"]:  # FR-006 / acceptance 1.3: full metadata on every passage
        for key in (
            "case_id",
            "doc_name",
            "doc_type",
            "version",
            "signature_status",
            "page",
            "section",
        ):
            assert p[key] is not None
    (entry,) = audit_rows("assistant.ask")
    assert entry.outcome == "success" and entry.target_type == "case" and entry.target_id == "A-101"
    assert entry.details["verified_parts"] == 2 and entry.details["meeting_status"] == "scheduled"
    assert COMBINED not in json.dumps(entry.details, ensure_ascii=False)


def test_meeting_update_without_reindex(db, lawyer, meetings_file):
    """Acceptance test 2: change the meeting, ask again, index untouched."""
    idx = index_path(get_settings().data_dir)
    before = (hashlib.sha256(idx.read_bytes()).hexdigest(), idx.stat().st_mtime_ns)
    lookup = MeetingLookup(meetings_file=meetings_file)
    scope = service.AskScope("case", "A-101")
    first = _ask(db, lawyer, scope, COMBINED, FakeWriter(_combined_writer), lookup)

    subprocess.run(  # the documented way to change a meeting (FR-014)
        [sys.executable, "-m", "app.case_system.set_meeting", "A-101", "2030-05-14T11:30"],
        cwd=BACKEND_DIR,
        env={**os.environ, "LEGALDESK_MEETINGS_FILE": str(meetings_file)},
        check=True,
        capture_output=True,
    )
    second = _ask(db, lawyer, scope, COMBINED, FakeWriter(_combined_writer), lookup)

    assert second["meeting"]["display"] == "14.05.2030 11:30 (שעון ישראל)"
    assert second["parts"][1]["verified"]
    assert first["parts"][0] == second["parts"][0]  # the document part and its source unchanged
    assert (hashlib.sha256(idx.read_bytes()).hexdigest(), idx.stat().st_mtime_ns) == before


def test_b202_partial(db, lawyer, meetings_file):
    """Acceptance test 3: 90 days from B-202, no meeting, no date."""
    writer = FakeWriter(_combined_writer)
    answer = _ask(
        db,
        lawyer,
        service.AskScope("case", "B-202"),
        COMBINED,
        writer,
        MeetingLookup(meetings_file=meetings_file),
    )
    assert (
        "[MEETING] get_next_meeting result: status: none · display: אין פגישה מתוכננת בתיק זה"
        in writer.requests[0].user
    )
    doc_part, meeting_part = answer["parts"]
    assert (
        doc_part["source"]["passage_id"] == B202_S4
        and doc_part["verified"]
        and "90" in doc_part["text"]
    )
    assert answer["meeting"]["status"] == "none" and "2030" not in meeting_part["text"]
    assert all(p["case_id"] == "B-202" for p in answer["retrieved"])


def test_no_source_payment_terms(db, lawyer, meetings_file):
    """Acceptance test 4: nothing about payment terms is cited."""
    writer = FakeWriter(
        RawAnswer(parts=[], not_found=["לא נמצא מקור או סעיף בנושא תנאי התשלום במסמכי התיק."])
    )
    answer = _ask(
        db,
        lawyer,
        service.AskScope("case", "A-101"),
        "מהם תנאי התשלום לפי ההסכם בתיק?",
        writer,
        MeetingLookup(meetings_file=meetings_file),
    )
    assert answer["parts"] == [] and answer["not_found"]


def test_mcp_unavailable(db, lawyer, meetings_file):
    """US3 scenario 3: the document part still answers; the meeting is 'unavailable'."""
    writer = FakeWriter(_combined_writer)
    answer = _ask(
        db,
        lawyer,
        service.AskScope("case", "A-101"),
        COMBINED,
        writer,
        MeetingLookup(meetings_file=meetings_file, command="no-such-python-xyz"),
    )
    assert answer["meeting"]["status"] == "unavailable"
    assert len(answer["parts"]) == 1 and answer["parts"][0]["verified"]
    assert answer["not_found"]


def test_case_isolation_90_days(db, lawyer, meetings_file):
    """Acceptance test 5: no B-202 passage reaches the writer or the answer."""
    writer = FakeWriter(_combined_writer)
    answer = _ask(
        db,
        lawyer,
        service.AskScope("case", "A-101"),
        "האם תקופת ההודעה המוקדמת היא 90 ימים?",
        writer,
        MeetingLookup(meetings_file=meetings_file),
    )
    assert answer["retrieved"] and all(p["case_id"] == "A-101" for p in answer["retrieved"])
    assert all(p.case_id == "A-101" for p in writer.requests[0].passages)
    assert "B-202" not in writer.requests[0].user and "90 ימים" not in "".join(
        p.text for p in writer.requests[0].passages
    )
    assert "90" not in answer["parts"][0]["text"]


def test_public_answer(db, lawyer):
    """Acceptance test 6: public passages only, with link; no MCP call."""
    question = "מה אורך ההודעה המוקדמת לפיטורים לעובד במשכורת חודשית עם ותק של יותר משנה?"

    def public_writer(req):
        p = next(p for p in req.passages if "חודש ימים" in p.text)
        return RawAnswer(
            parts=[_part("הודעה מוקדמת של חודש ימים.", "חודש ימים", p.passage_id)], not_found=[]
        )

    def no_mcp(case_id):
        raise AssertionError("public scope must not call MCP")

    writer = FakeWriter(public_writer)
    answer = _ask(db, lawyer, service.AskScope("public"), question, writer, no_mcp)
    assert answer["meeting"] is None and "[MEETING]" not in writer.requests[0].user
    assert all(p["collection"] == "public" for p in answer["retrieved"])
    source = answer["parts"][0]["source"]
    assert answer["parts"][0]["verified"]
    assert source["url"].startswith("https://") and source["source_name"] and source["publisher"]


def test_public_not_covered(db, lawyer):
    """Acceptance test 7."""
    writer = FakeWriter(
        RawAnswer(parts=[], not_found=["לא נמצא מידע מספיק במקורות שנאספו בנושא שכר מינימום."])
    )
    answer = _ask(
        db, lawyer, service.AskScope("public"), "מהו שכר המינימום בישראל?", writer, lambda c: None
    )
    assert answer["parts"] == [] and answer["not_found"]
    assert all(p["collection"] == "public" for p in answer["retrieved"])
