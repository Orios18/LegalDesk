"""Live meeting lookup through the real MCP server (FR-012, FR-013; contracts/mcp-tool.md).

One MCP call per case question, never cached: the server is spawned, asked, and closed, so a
change in the case-management data shows on the next question.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any

from mcp import Client

from app.case_system.client import server_parameters

log = logging.getLogger("legaldesk.assistant")

TOOL = "get_next_meeting"
SOURCE = "mcp:get_next_meeting"
UNAVAILABLE_DISPLAY = "לא ניתן היה לאחזר את מועד הפגישה ממערכת התיקים"


class MeetingLookup:
    """Callable ``(case_id) -> meeting result``. Every error becomes ``status = unavailable``."""

    def __init__(
        self,
        timeout_seconds: float = 10.0,
        meetings_file: Path | None = None,
        command: str | None = None,
    ):
        self.timeout_seconds = timeout_seconds
        self.meetings_file = meetings_file
        self.command = command

    async def _call(self, case_id: str) -> dict[str, Any]:
        params = server_parameters(self.meetings_file, self.command)
        async with Client(params, read_timeout_seconds=self.timeout_seconds) as client:
            result = await client.call_tool(TOOL, {"case_id": case_id})
        if result.is_error:
            raise RuntimeError(f"{TOOL} returned an error")
        payload = result.structured_content
        if not payload or "status" not in payload:
            payload = json.loads(result.content[0].text)
        return dict(payload)

    def __call__(self, case_id: str) -> dict[str, Any]:
        started = time.monotonic()
        try:
            payload = asyncio.run(asyncio.wait_for(self._call(case_id), self.timeout_seconds))
            if payload.get("status") not in {"scheduled", "none", "unknown_case"}:
                raise ValueError(f"unexpected tool result status {payload.get('status')!r}")
        except Exception as exc:  # noqa: BLE001  # any failure -> unavailable (fail visibly)
            log.warning("MCP %s failed for %s: %r", TOOL, case_id, exc)
            payload = {"case_id": case_id, "status": "unavailable", "display": UNAVAILABLE_DISPLAY}
        log.info(
            "MCP %s case=%s status=%s in %.2fs",
            TOOL,
            case_id,
            payload["status"],
            time.monotonic() - started,
        )
        payload["source"] = SOURCE
        return payload
