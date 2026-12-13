"""Meeting data of the mock case-management system (data-model.md Meeting; research R7).

``meetings.json`` is read fresh on every call (no cache), so an edit is visible on the very next
lookup without restarting anything or rebuilding the knowledge-base index.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

MEETINGS_ENV = "LEGALDESK_MEETINGS_FILE"
DEFAULT_MEETINGS = Path(__file__).resolve().parents[3] / "data" / "case_system" / "meetings.json"
DEFAULT_TZ = "Asia/Jerusalem"
TZ_LABELS = {"Asia/Jerusalem": "שעון ישראל"}

NONE_DISPLAY = "אין פגישה מתוכננת בתיק זה"
UNKNOWN_DISPLAY = "התיק אינו מוכר במערכת התיקים"


def meetings_path() -> Path:
    override = os.environ.get(MEETINGS_ENV)
    return Path(override) if override else DEFAULT_MEETINGS


def read_all(path: Path | None = None) -> dict[str, Any]:
    data = json.loads((path or meetings_path()).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("meetings.json must be a JSON object of case_id -> meeting or null")
    return data


def write_all(data: dict[str, Any], path: Path | None = None) -> None:
    """Atomic write: a reader never sees a half-written file."""
    target = path or meetings_path()
    tmp = target.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(target)


def display(start: datetime, tz_name: str) -> str:
    label = TZ_LABELS.get(tz_name, tz_name)
    return f"{start:%d.%m.%Y %H:%M} ({label})"


def next_meeting(case_id: str, path: Path | None = None) -> dict[str, Any]:
    """The tool result for ``case_id`` (contracts/mcp-tool.md, Output)."""
    data = read_all(path)
    if case_id not in data:
        return {"case_id": case_id, "status": "unknown_case", "display": UNKNOWN_DISPLAY}
    entry = data[case_id]
    if not entry:
        return {"case_id": case_id, "status": "none", "display": NONE_DISPLAY}
    tz_name = entry.get("timezone") or DEFAULT_TZ
    start = datetime.fromisoformat(entry["start"]).replace(tzinfo=ZoneInfo(tz_name))
    return {
        "case_id": case_id,
        "status": "scheduled",
        "start": start.isoformat(timespec="seconds"),
        "timezone": tz_name,
        "display": display(start, tz_name),
    }
