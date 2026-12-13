"""Tiny MCP client: ask the real server for a case's next meeting and print the result.

uv run python -m app.case_system.check_meeting A-101
"""

from __future__ import annotations

import asyncio
import json
import sys

from mcp import Client

from app.case_system.client import server_parameters


async def _check(case_id: str) -> None:
    async with Client(server_parameters()) as client:
        tools = await client.list_tools()
        print("tools:", [t.name for t in tools.tools])
        result = await client.call_tool("get_next_meeting", {"case_id": case_id})
        payload = result.structured_content or json.loads(result.content[0].text)
        print(json.dumps(payload, ensure_ascii=False, indent=2))


def _utf8_stdout() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")


def main() -> int:
    _utf8_stdout()
    if len(sys.argv) != 2:
        print("usage: python -m app.case_system.check_meeting <case_id>", file=sys.stderr)
        return 2
    asyncio.run(_check(sys.argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
