# MCP Contract: Mock Case-Management Server (002)

**Server name**: `legaldesk-case-system` · **Transport**: stdio · **Start**:
`uv run python -m app.case_system.mcp_server` (from `backend/`). The backend spawns it per
question; it can also be inspected manually with any MCP client.

The server exposes exactly **one tool** and no resources or prompts. It never writes data.

## Tool `get_next_meeting`

**Description (as registered)**: "Return the next scheduled client meeting of a case from the
firm's case-management system, or state that none is scheduled."

**Input**
```json
{ "case_id": "A-101" }
```
`case_id`: string, required.

**Output** (JSON text content; the same object for every call shape)

| status | Fields | Meaning |
|---|---|---|
| `scheduled` | `case_id`, `start` (ISO-8601 with offset), `timezone` (IANA), `display` | next meeting exists |
| `none` | `case_id`, `display` = "אין פגישה מתוכננת בתיק זה" | case known, nothing scheduled |
| `unknown_case` | `case_id`, `display` = "התיק אינו מוכר במערכת התיקים" | no such case |

Example:
```json
{ "case_id": "A-101", "status": "scheduled", "start": "2030-05-12T10:00:00+03:00",
  "timezone": "Asia/Jerusalem", "display": "12.05.2030 10:00 (שעון ישראל)" }
```

**Rules**
- Reads `data/case_system/meetings.json` on every call (no caching), so edits take effect on the
  next call without restarting anything or rebuilding the KB index.
- `display` is the exact text answers must quote for the meeting part (verification).
- Errors (unreadable data file) return an MCP tool error; the backend maps any error or a call
  over 10 s to `status = "unavailable"`.

## Changing a meeting (not through the tool)

```text
uv run python -m app.case_system.set_meeting A-101 2030-05-14T11:30
uv run python -m app.case_system.set_meeting A-101 --none
uv run python -m app.case_system.set_meeting A-101 2030-05-12T10:00   # reset
```
Times are Israel local time (Asia/Jerusalem).
