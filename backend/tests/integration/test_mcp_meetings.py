"""The real MCP server over stdio against a temporary meetings file (T022)."""

import asyncio
import json
import shutil
from pathlib import Path

import pytest
from mcp import Client

from app.case_system.client import server_parameters
from app.case_system.store import DEFAULT_MEETINGS
from app.modules.assistant.meetings import UNAVAILABLE_DISPLAY, MeetingLookup


@pytest.fixture
def meetings_file(tmp_path: Path) -> Path:
    target = tmp_path / "meetings.json"
    shutil.copyfile(DEFAULT_MEETINGS, target)
    return target


def test_scheduled_meeting_has_israel_offset(meetings_file):
    result = MeetingLookup(meetings_file=meetings_file)("A-101")
    assert result["status"] == "scheduled"
    assert result["start"] == "2030-05-12T10:00:00+03:00"
    assert result["timezone"] == "Asia/Jerusalem"
    assert result["display"] == "12.05.2030 10:00 (שעון ישראל)"
    assert result["source"] == "mcp:get_next_meeting"


def test_no_meeting(meetings_file):
    result = MeetingLookup(meetings_file=meetings_file)("B-202")
    assert result["status"] == "none" and result["display"] == "אין פגישה מתוכננת בתיק זה"


def test_unknown_case(meetings_file):
    assert MeetingLookup(meetings_file=meetings_file)("Z-999")["status"] == "unknown_case"


def test_change_is_seen_on_the_next_call(meetings_file):
    data = json.loads(meetings_file.read_text(encoding="utf-8"))
    data["A-101"] = {"start": "2030-05-14T11:30", "timezone": "Asia/Jerusalem"}
    meetings_file.write_text(json.dumps(data), encoding="utf-8")
    result = MeetingLookup(meetings_file=meetings_file)("A-101")
    assert result["display"] == "14.05.2030 11:30 (שעון ישראל)"


def test_server_exposes_only_get_next_meeting(meetings_file):
    async def tools():
        async with Client(server_parameters(meetings_file)) as client:
            listed = await client.list_tools()
            prompts = await client.list_prompts()
            resources = await client.list_resources()
        return [t.name for t in listed.tools], prompts.prompts, resources.resources

    names, prompts, resources = asyncio.run(tools())
    assert names == ["get_next_meeting"] and prompts == [] and resources == []


def test_bad_server_command_is_unavailable(meetings_file):
    result = MeetingLookup(meetings_file=meetings_file, command="no-such-python-xyz")("A-101")
    assert result["status"] == "unavailable" and result["display"] == UNAVAILABLE_DISPLAY


def test_unreadable_data_is_unavailable(tmp_path):
    broken = tmp_path / "meetings.json"
    broken.write_text("{not json", encoding="utf-8")
    assert MeetingLookup(meetings_file=broken)("A-101")["status"] == "unavailable"
