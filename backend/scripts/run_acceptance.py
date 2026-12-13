"""Run the seven acceptance tests with the real Claude writer and the real MCP server, and write
``test-results.md`` at the repository root (FR-019; research R8, R9).

    cd backend
    uv run python -m alembic upgrade head && uv run python -m app.seed   # once
    uv run python -m app.modules.kb.index                                 # once
    uv run python scripts/run_acceptance.py

Needs ANTHROPIC_API_KEY in .env and the database running (questions are audited). Runs as the
seed ``lawyer`` user, who is assigned to both mock cases. Failed tests are recorded, not hidden.
The A-101 meeting is restored afterwards whatever happens.
"""

from __future__ import annotations

import hashlib
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

import app  # noqa: E402,F401  # pure-Python SQLAlchemy mode before SQLAlchemy loads
from app.case_system import store  # noqa: E402
from app.case_system.set_meeting import set_meeting  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.db import new_session  # noqa: E402
from app.errors import AppError  # noqa: E402
from app.modules.assistant import service  # noqa: E402
from app.modules.assistant.llm import ClaudeWriter  # noqa: E402
from app.modules.assistant.meetings import MeetingLookup  # noqa: E402
from app.modules.audit.service import AuditWriter  # noqa: E402
from app.modules.kb.index import index_path  # noqa: E402
from app.modules.users.models import User  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "test-results.md"
COMBINED = "מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח?"
ADDENDUM = "A-101-addendum#p1-s2"
B202_S4 = "B-202-contract#p1-s4"
DATE_RE = re.compile(r"\d{1,2}[./]\d{1,2}[./]\d{2,4}")


@dataclass
class Check:
    name: str
    ok: bool


@dataclass
class Result:
    number: int
    title: str
    scope: service.AskScope
    question: str
    expected: str
    answer: dict[str, Any] | None = None
    error: str | None = None
    checks: list[Check] = field(default_factory=list)
    seconds: float = 0.0
    extra: list[str] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return self.error is None and bool(self.checks) and all(c.ok for c in self.checks)


def _parts(answer: dict[str, Any], kind: str | None = None, pid: str | None = None) -> list[dict]:
    out = []
    for p in answer["parts"]:
        src = p["source"]
        if kind and src["kind"] != kind:
            continue
        if pid and src.get("passage_id") != pid:
            continue
        out.append(p)
    return out


def _verified_with(parts: list[dict], *needles: str) -> bool:
    return any(p["verified"] and all(n in p["text"] + p["quote"] for n in needles) for p in parts)


def _no_superseded_as_answer(a: dict[str, Any]) -> bool:
    """30 (contract) and 60 (draft) may appear only in parts that cite those passages."""
    for p in a["parts"]:
        standing = p["source"].get("standing")
        if standing == "governing" or p["source"]["kind"] == "meeting":
            if re.search(r"\b(30|60)\s*ימים", p["text"]):
                return False
    return True


def check_combined_a101(a: dict[str, Any], date: str, time_: str) -> list[Check]:
    return [
        Check(
            "45 ימים, מצוטט ומאומת מהנספח החתום (עמוד 1, סעיף 2)",
            _verified_with(_parts(a, pid=ADDENDUM), "45"),
        ),
        Check(
            f"הפגישה {date} {time_} מצוטטת ומאומתת ממערכת התיקים (MCP)",
            _verified_with(_parts(a, kind="meeting"), date, time_),
        ),
        Check(
            "מקור הפגישה הוא mcp:get_next_meeting",
            (a["meeting"] or {}).get("source") == "mcp:get_next_meeting",
        ),
        Check(
            "30 ימים (חוזה, הוחלף) ו-60 ימים (טיוטה) אינם ניתנים כתשובה",
            _no_superseded_as_answer(a),
        ),
        Check(
            "כל הקטעים שאוחזרו שייכים ל-A-101", all(p["case_id"] == "A-101" for p in a["retrieved"])
        ),
    ]


def check_b202(a: dict[str, Any]) -> list[Check]:
    meeting_text = " ".join(p["text"] for p in _parts(a, kind="meeting")) + " ".join(a["not_found"])
    return [
        Check(
            "90 ימים, מצוטט ומאומת מחוזה B-202 (עמוד 1, סעיף 4)",
            _verified_with(_parts(a, pid=B202_S4), "90"),
        ),
        Check("מערכת התיקים החזירה 'אין פגישה'", (a["meeting"] or {}).get("status") == "none"),
        Check("התשובה אומרת שאין פגישה מתוכננת", "אין" in meeting_text or "לא" in meeting_text),
        Check("אין תאריך בתשובה", not any(DATE_RE.search(p["text"]) for p in a["parts"])),
        Check(
            "כל הקטעים שאוחזרו שייכים ל-B-202", all(p["case_id"] == "B-202" for p in a["retrieved"])
        ),
    ]


def check_payment(a: dict[str, Any]) -> list[Check]:
    return [
        Check("התשובה מציינת שלא נמצא מקור או סעיף", bool(a["not_found"])),
        Check(
            "אין חלק שממציא תנאי תשלום",
            not any(re.search(r"תשלום|שכר|₪|\d+\s*ש\"ח", p["text"]) for p in a["parts"]),
        ),
    ]


def check_isolation(a: dict[str, Any]) -> list[Check]:
    return [
        Check(
            "0 קטעים מ-B-202 בין הקטעים שאוחזרו",
            bool(a["retrieved"]) and all(p["case_id"] == "A-101" for p in a["retrieved"]),
        ),
        Check(
            "אף חלק אינו מצטט את B-202",
            not any(str(p["source"].get("passage_id", "")).startswith("B-202") for p in a["parts"]),
        ),
        Check("התשובה נותנת 45 ימים מהנספח, לא 90", _verified_with(_parts(a, pid=ADDENDUM), "45")),
    ]


def check_public(a: dict[str, Any]) -> list[Check]:
    public = [p for p in _parts(a, kind="passage") if p["source"].get("url")]
    return [
        Check(
            "רק קטעים ממקורות ציבוריים אוחזרו",
            all(p["collection"] == "public" for p in a["retrieved"]),
        ),
        Check("חלק מאומת עם שם מקור וקישור", any(p["verified"] for p in public)),
        Check("התשובה: חודש ימים", _verified_with(public, "חודש")),
        Check("אין קריאה למערכת התיקים", a["meeting"] is None),
    ]


def check_public_missing(a: dict[str, Any]) -> list[Check]:
    return [
        Check("התשובה אומרת במפורש שלא נמצא מידע מספיק", bool(a["not_found"])),
        Check(
            "אין סכום שכר מינימום בתשובה",
            not any(re.search(r"\d[\d,.]*\s*(₪|ש\"ח|שקל)", p["text"]) for p in a["parts"]),
        ),
        Check(
            "רק קטעים ממקורות ציבוריים אוחזרו",
            all(p["collection"] == "public" for p in a["retrieved"]),
        ),
    ]


def _index_fingerprint() -> tuple[str, int]:
    idx = index_path(get_settings().data_dir)
    return hashlib.sha256(idx.read_bytes()).hexdigest(), idx.stat().st_mtime_ns


def run() -> int:
    settings = get_settings()
    if not settings.assistant_enabled:
        print("ANTHROPIC_API_KEY is not set in .env: the acceptance run needs the real model.")
        return 2
    writer = ClaudeWriter(
        settings.anthropic_api_key, settings.assistant_model, settings.assistant_timeout_seconds
    )
    meetings = MeetingLookup(settings.mcp_timeout_seconds)
    original_meetings = store.meetings_path().read_bytes()  # restored byte for byte
    a101, b202, public = (
        service.AskScope("case", "A-101"),
        service.AskScope("case", "B-202"),
        service.AskScope("public"),
    )

    def ask(result: Result, check: Callable[[dict[str, Any]], list[Check]]) -> None:
        started = time.monotonic()
        with new_session() as db:
            user = db.scalar(select(User).where(User.username == "lawyer"))
            if user is None:
                raise SystemExit("seed user 'lawyer' not found: run python -m app.seed")
            try:
                result.answer = service.ask(
                    db,
                    user,
                    result.scope,
                    result.question,
                    settings=settings,
                    writer=writer,
                    meetings=meetings,
                    audit=AuditWriter(),
                )
                db.commit()
                result.checks = check(result.answer)
            except AppError as exc:
                result.error = f"{exc.code}: {exc.message}"
        result.seconds = time.monotonic() - started
        print(
            f"test {result.number}: {'PASS' if result.passed else 'FAIL'} ({result.seconds:.1f}s)"
        )

    results = [
        Result(
            1,
            "שאלה משולבת, תיק A-101",
            a101,
            COMBINED,
            "45 ימים לפי הנספח החתום (עמוד 1, סעיף 2), והפגישה 12.05.2030 10:00 (שעון ישראל) "
            "ממערכת התיקים.",
        ),
        Result(
            2,
            "עדכון פגישה ללא אינדוקס מחדש",
            a101,
            COMBINED,
            "אחרי העברת הפגישה ל-14.05.2030 11:30: השעה החדשה מוצגת, האינדקס לא נבנה מחדש, "
            "ומקור ההודעה המוקדמת (הנספח, עמוד 1, סעיף 2) לא השתנה.",
        ),
        Result(
            3,
            "מידע חלקי, תיק B-202",
            b202,
            COMBINED,
            "90 ימים לפי חוזה B-202 (עמוד 1, סעיף 4), ואמירה שאין פגישה מתוכננת, בלי תאריך.",
        ),
        Result(
            4,
            "אין מקור (תנאי תשלום)",
            a101,
            "מהם תנאי התשלום לפי ההסכם בתיק?",
            '"לא נמצא מקור או סעיף" ואין תשובה מומצאת.',
        ),
        Result(
            5,
            "בידוד בין תיקים",
            a101,
            "האם תקופת ההודעה המוקדמת היא 90 ימים?",
            "0 קטעים מ-B-202 בין הקטעים שאוחזרו; התשובה לא טוענת ל-90 ימים.",
        ),
        Result(
            6,
            "מקור ציבורי",
            public,
            "כמה זמן הודעה מוקדמת לפיטורים מגיעה לעובד במשכורת חודשית שעובד יותר משנה?",
            "תשובה (חודש ימים) עם שם המקור, הקישור והקטע הרלוונטי.",
        ),
        Result(
            7,
            "לא קיים במקורות הציבוריים",
            public,
            "מהו שכר המינימום בישראל?",
            "תשובה מפורשת שלא נמצא מידע מספיק במקורות שנאספו.",
        ),
    ]
    try:
        ask(results[0], lambda a: check_combined_a101(a, "12.05.2030", "10:00"))
        before = _index_fingerprint()
        set_meeting("A-101", "2030-05-14T11:30")
        ask(results[1], lambda a: check_combined_a101(a, "14.05.2030", "11:30"))
        after = _index_fingerprint()
        same_source = bool(results[0].answer and results[1].answer) and (
            {p["source"].get("passage_id") for p in _parts(results[0].answer, kind="passage")}
            == {p["source"].get("passage_id") for p in _parts(results[1].answer, kind="passage")}
        )
        results[1].checks += [
            Check("kb_index.json לא השתנה (SHA-256 ו-mtime זהים)", before == after),
            Check("מקורות המסמכים זהים לתשובה הקודמת", same_source),
        ]
        results[1].extra.append(
            f"SHA-256 של האינדקס לפני ואחרי: `{before[0][:16]}…` / `{after[0][:16]}…`"
        )
        store.meetings_path().write_bytes(original_meetings)
        ask(results[2], check_b202)
        ask(results[3], check_payment)
        ask(results[4], check_isolation)
        ask(results[5], check_public)
        ask(results[6], check_public_missing)
    finally:
        store.meetings_path().write_bytes(original_meetings)

    write_report(results, settings.assistant_model)
    passed = sum(r.passed for r in results)
    print(f"{passed}/{len(results)} passed -> {RESULTS}")
    return 0 if passed == len(results) else 1


def _source_text(src: dict[str, Any]) -> str:
    if src["kind"] == "meeting":
        return "מערכת התיקים (MCP, get_next_meeting)"
    if src.get("url"):
        return (
            f"{src['source_name']} · {src['publisher']} · {src.get('section_title')} · {src['url']}"
        )
    return (
        f"{src['doc_name']} · {src['doc_type']} · גרסה {src['version']} · "
        f"{src['signature_status']} · עמוד {src['page']} · סעיף {src['section']} · "
        f"{src['standing']} (`{src['passage_id']}`)"
    )


def write_report(results: list[Result], model: str) -> None:
    now = datetime.now(ZoneInfo("Asia/Jerusalem")).strftime("%d.%m.%Y %H:%M")
    passed = sum(r.passed for r in results)
    lines = [
        "# Test results: Case Q&A Assistant (002)",
        "",
        f"Generated by `backend/scripts/run_acceptance.py` on {now} (Israel time), "
        f"model `{model}`, real MCP server `legaldesk-case-system`, user `lawyer`. "
        "Every result below is the actual "
        "output of that run; failed tests are kept.",
        "",
        f"**Summary: {passed}/{len(results)} passed.**",
        "",
        "| # | Test | Result | Time |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {r.number} | {r.title} | {'✅ PASS' if r.passed else '❌ FAIL'} | {r.seconds:.1f}s |"
        for r in results
    ]
    for r in results:
        lines += [
            "",
            f"## Test {r.number}: {r.title} — {'PASS' if r.passed else 'FAIL'}",
            "",
            f"**Question** ({'case ' + r.scope.case_id if r.scope.case_id else 'public sources'}): "
            f"{r.question}",
            "",
            f"**Expected:** {r.expected}",
            "",
        ]
        if r.error:
            lines += [f"**Error:** {r.error}", ""]
            continue
        a = r.answer or {}
        lines.append("**Actual answer:**")
        lines.append("")
        for p in a.get("parts", []):
            flag = "verified" if p["verified"] else "**UNVERIFIED**"
            lines.append(f"- {p['text']}  ")
            lines.append(f'  Source: {_source_text(p["source"])}; quote: "{p["quote"]}" ({flag})')
        for n in a.get("not_found", []):
            lines.append(f"- Not found: {n}")
        if a.get("meeting"):
            lines += [
                "",
                f"**Meeting (MCP):** status `{a['meeting']['status']}`, {a['meeting']['display']}",
            ]
        lines += ["", f"**Retrieved passages ({len(a.get('retrieved', []))}):**", ""]
        for p in a.get("retrieved", []):
            where = (
                f"{p['case_id']} · {p['doc_name']} · {p['signature_status']} · עמוד {p['page']} · "
                f"סעיף {p['section']} · {p['standing']}"
                if p["collection"] == "case"
                else f"{p['doc_name']} · {p['publisher']} · {p['section_title']}"
            )
            lines.append(f"- `{p['passage_id']}` ({where})")
            if r.number == 5:
                lines.append(f"  > {p['text']}")
        lines += ["", "**Checks:**", ""]
        lines += [f"- {'✅' if c.ok else '❌'} {c.name}" for c in r.checks]
        lines += [f"- {e}" for e in r.extra]
    RESULTS.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(run())
