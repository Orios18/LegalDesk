"""Change a meeting in the mock case-management data (FR-014; never through the MCP tool).

    uv run python -m app.case_system.set_meeting A-101 2030-05-14T11:30
    uv run python -m app.case_system.set_meeting B-202 --none

Times are local time in the case's time zone (Asia/Jerusalem by default).
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime

from app.case_system import store


def set_meeting(case_id: str, start: str | None) -> dict:
    data = store.read_all()
    if start is None:
        data[case_id] = None
    else:
        parsed = datetime.strptime(start, "%Y-%m-%dT%H:%M")  # validates the format
        tz = (data.get(case_id) or {}).get("timezone", store.DEFAULT_TZ)
        data[case_id] = {"start": parsed.strftime("%Y-%m-%dT%H:%M"), "timezone": tz}
    store.write_all(data)
    return store.next_meeting(case_id)


def _utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    _utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("case_id")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("start", nargs="?", help="YYYY-MM-DDTHH:MM, local time")
    group.add_argument("--none", action="store_true", help="no meeting scheduled")
    args = parser.parse_args(argv)
    try:
        result = set_meeting(args.case_id, None if args.none else args.start)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"{result['case_id']}: {result['display']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
