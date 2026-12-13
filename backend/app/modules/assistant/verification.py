"""Server-side handling of the model's answer (contracts/llm-answer.md, FR-005).

A part is ``verified`` only when its quote really occurs in the cited source. Citations of
passages that were not sent in this request are dropped, never looked up in the full index.
"""

from __future__ import annotations

import re
from typing import Any

from app.modules.assistant.llm import RawAnswer
from app.modules.kb.documents import Passage

_NIQQUD_RE = re.compile(r"[֑-ׇ]")
_QUOTE_MARKS_RE = re.compile(r"[\"'`״׳“”„‘’«»]")
_NON_WORD_RE = re.compile(r"[^\w]+", re.UNICODE)
_FINALS = str.maketrans({"ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"})

NOT_RETRIEVED_NOTE = "בתשובה צוטט מקור שלא אוחזר עבור שאלה זו, והחלק הושמט."
MEETING_NOT_ALLOWED_NOTE = "בתשובה הופיע מידע על פגישה שאינו זמין בהיקף זה, והחלק הושמט."


class InvalidAnswer(ValueError):
    """The model returned nothing usable (no parts and nothing marked as not found)."""


def normalize(text: str) -> str:
    text = _NIQQUD_RE.sub("", text)
    text = _QUOTE_MARKS_RE.sub("", text)
    text = _NON_WORD_RE.sub(" ", text.replace("_", " ")).translate(_FINALS).lower()
    return " ".join(text.split())


def quote_in(quote: str, source_text: str) -> bool:
    needle = normalize(quote)
    return bool(needle) and needle in normalize(source_text)


def passage_source(p: Passage) -> dict[str, Any]:
    if p.collection == "public":
        return {
            "kind": "passage",
            "passage_id": p.passage_id,
            "source_name": p.doc_name,
            "publisher": p.publisher,
            "url": p.url,
            "accessed": p.accessed,
            "section_title": p.section_title,
        }
    return {
        "kind": "passage",
        "passage_id": p.passage_id,
        "case_id": p.case_id,
        "doc_name": p.doc_name,
        "doc_type": p.doc_type,
        "version": p.version,
        "signature_status": p.signature_status,
        "page": p.page,
        "section": p.section,
        "section_title": p.section_title,
        "standing": p.standing,
        "superseded_by": p.superseded_by,
    }


def verify(
    raw: RawAnswer, sent: list[Passage], meeting: dict[str, Any] | None
) -> tuple[list[dict[str, Any]], list[str]]:
    by_id = {p.passage_id: p for p in sent}
    parts: list[dict[str, Any]] = []
    not_found = [n.strip() for n in raw.not_found if n.strip()]

    for part in raw.parts:
        if part.source_kind == "meeting":
            if meeting is None:
                not_found.append(MEETING_NOT_ALLOWED_NOTE)
                continue
            parts.append(
                {
                    "text": part.text,
                    "quote": part.quote,
                    "verified": quote_in(part.quote, str(meeting.get("display", ""))),
                    "source": {"kind": "meeting", "tool": "get_next_meeting"},
                }
            )
            continue
        passage = by_id.get(part.passage_id or "")
        if passage is None:
            not_found.append(NOT_RETRIEVED_NOTE)
            continue
        parts.append(
            {
                "text": part.text,
                "quote": part.quote,
                "verified": quote_in(part.quote, passage.text),
                "source": passage_source(passage),
            }
        )

    if not parts and not not_found:
        raise InvalidAnswer("the model returned no parts and nothing marked as not found")
    return parts, list(dict.fromkeys(not_found))
