"""How to start the MCP server as a subprocess (shared by the backend and check_meeting)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from mcp import StdioServerParameters

BACKEND_DIR = Path(__file__).resolve().parents[2]


def server_parameters(
    meetings_file: Path | None = None, command: str | None = None
) -> StdioServerParameters:
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    if meetings_file is not None:
        env["LEGALDESK_MEETINGS_FILE"] = str(meetings_file)
    return StdioServerParameters(
        command=command or sys.executable,
        args=["-m", "app.case_system.mcp_server"],
        cwd=str(BACKEND_DIR),
        env=env,
    )
