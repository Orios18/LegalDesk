"""MCP server ``legaldesk-case-system`` with one read-only tool (contracts/mcp-tool.md).

Run (stdio):  uv run python -m app.case_system.mcp_server   (from backend/)
The backend spawns it once per case question; any MCP client can also inspect it.
"""

from __future__ import annotations

from typing import Any

from mcp.server.mcpserver import MCPServer

from app.case_system import store

mcp = MCPServer(
    "legaldesk-case-system",
    instructions="Mock case-management system of the LegalDesk course project (fictional data).",
)


@mcp.tool(
    name="get_next_meeting",
    description=(
        "Return the next scheduled client meeting of a case from the firm's case-management "
        "system, or state that none is scheduled."
    ),
)
def get_next_meeting(case_id: str) -> dict[str, Any]:
    return store.next_meeting(case_id)


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
