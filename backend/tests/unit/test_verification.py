"""contracts/llm-answer.md "Server-side handling" (T023)."""

import pytest

from app.modules.assistant.llm import RawAnswer, RawPart
from app.modules.assistant.verification import (
    MEETING_NOT_ALLOWED_NOTE,
    NOT_RETRIEVED_NOTE,
    InvalidAnswer,
    normalize,
    verify,
)
from app.modules.kb.documents import Passage

ADDENDUM = Passage(
    passage_id="A-101-addendum#p1-s2",
    collection="case",
    case_id="A-101",
    doc_id="A-101-addendum",
    doc_name="נספח",
    text="תיקון לסעיף 4 בחוזה: תקופת ההודעה המוקדמת תהיה 45 ימים. במקרה של סתירה, הוראה זו גוברת.",
    section="2",
    page=1,
    standing="governing",
)
MEETING = {"status": "scheduled", "display": "12.05.2030 10:00 (שעון ישראל)"}


def _answer(*parts: RawPart, not_found: list[str] | None = None) -> RawAnswer:
    return RawAnswer(parts=list(parts), not_found=not_found or [])


def _part(quote: str, passage_id: str | None = "A-101-addendum#p1-s2", kind="passage") -> RawPart:
    return RawPart(text="טקסט", source_kind=kind, passage_id=passage_id, quote=quote)


def test_exact_quote_is_verified():
    parts, _ = verify(_answer(_part("תקופת ההודעה המוקדמת תהיה 45 ימים")), [ADDENDUM], None)
    assert parts[0]["verified"] is True
    assert parts[0]["source"]["passage_id"] == ADDENDUM.passage_id
    assert parts[0]["source"]["standing"] == "governing"


def test_punctuation_whitespace_and_finals_do_not_matter():
    quote = "תקופת  ההודעה המוקדמת, תהיה 45 ימימ"  # final mem folded, extra space, comma
    parts, _ = verify(_answer(_part(quote)), [ADDENDUM], None)
    assert parts[0]["verified"] is True


def test_invented_quote_is_unverified():
    parts, _ = verify(_answer(_part("תקופת ההודעה המוקדמת תהיה 90 ימים")), [ADDENDUM], None)
    assert parts[0]["verified"] is False


def test_empty_quote_is_unverified():
    parts, _ = verify(_answer(_part("  ")), [ADDENDUM], None)
    assert parts[0]["verified"] is False


def test_passage_not_sent_is_dropped_with_a_note():
    parts, not_found = verify(_answer(_part("45 ימים", "B-202-contract#p1-s4")), [ADDENDUM], None)
    assert parts == [] and not_found == [NOT_RETRIEVED_NOTE]


def test_meeting_part_is_verified_against_display():
    parts, _ = verify(
        _answer(_part("12.05.2030 10:00 (שעון ישראל)", None, "meeting")), [ADDENDUM], MEETING
    )
    assert parts[0]["verified"] is True and parts[0]["source"]["kind"] == "meeting"
    parts, _ = verify(_answer(_part("13.05.2030 10:00", None, "meeting")), [ADDENDUM], MEETING)
    assert parts[0]["verified"] is False


def test_meeting_part_in_public_scope_is_rejected():
    parts, not_found = verify(_answer(_part("12.05.2030", None, "meeting")), [], None)
    assert parts == [] and not_found == [MEETING_NOT_ALLOWED_NOTE]


def test_nothing_at_all_is_invalid():
    with pytest.raises(InvalidAnswer):
        verify(_answer(), [ADDENDUM], None)


def test_not_found_only_is_valid():
    parts, not_found = verify(_answer(not_found=["לא נמצא"]), [ADDENDUM], None)
    assert parts == [] and not_found == ["לא נמצא"]


def test_normalize_removes_niqqud_and_quote_marks():
    assert normalize('בְּעֵ"מ') == normalize("בעמ")
