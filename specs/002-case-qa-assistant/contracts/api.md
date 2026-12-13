# API Contract: Assistant (002)

All routes are under `/api`, need a signed-in session cookie, and follow the 001 error envelope
`{code, message, details}` (Hebrew `message`). POST requires the frontend `Origin` (001 CSRF rule).

## GET /api/assistant/scopes

Lists what the current user may ask about.

**200**
```json
{
  "enabled": true,
  "cases": [ { "case_id": "A-101", "title": "..." }, { "case_id": "B-202", "title": "..." } ],
  "public": true
}
```
- `cases`: partner → all registry cases; lawyer → cases where they are assigned; admin → `[]`.
- `public`: true when the user has `assistant.public_ask`.
- `enabled`: false when no LLM key is configured (`ASSISTANT_ENABLED` off). The page then shows
  "העוזר אינו מוגדר" and disables asking.

## POST /api/assistant/ask

**Request**
```json
{ "scope": { "kind": "case", "case_id": "A-101" }, "question": "מה תקופת ההודעה המוקדמת..." }
```
or `{ "scope": { "kind": "public" }, "question": "..." }`.

Validation: `question` stripped, 1–1000 characters; `scope.kind` ∈ {case, public}; `case_id`
required iff kind = case and must exist in the registry.

**200**
```json
{
  "scope": { "kind": "case", "case_id": "A-101" },
  "parts": [
    {
      "text": "תקופת ההודעה המוקדמת היא 45 ימים.",
      "quote": "תקופת ההודעה המוקדמת תהיה 45 ימים",
      "verified": true,
      "source": {
        "kind": "passage", "passage_id": "A-101-addendum#p1-s2",
        "doc_name": "נספח להסכם העבודה", "doc_type": "addendum", "version": "1.0",
        "signature_status": "signed", "page": 1, "section": "2", "standing": "governing"
      }
    },
    {
      "text": "הפגישה הבאה עם הלקוח נקבעה ל-12.05.2030 בשעה 10:00 (שעון ישראל).",
      "quote": "12.05.2030 10:00 (שעון ישראל)",
      "verified": true,
      "source": { "kind": "meeting", "tool": "get_next_meeting" }
    }
  ],
  "not_found": [],
  "meeting": {
    "status": "scheduled", "start": "2030-05-12T10:00:00+03:00", "timezone": "Asia/Jerusalem",
    "display": "12.05.2030 10:00 (שעון ישראל)", "source": "mcp:get_next_meeting"
  },
  "retrieved": [ { "passage_id": "A-101-addendum#p1-s2", "case_id": "A-101", "doc_name": "...",
                   "doc_type": "addendum", "version": "1.0", "signature_status": "signed",
                   "page": 1, "section": "2", "standing": "governing", "text": "..." } ],
  "model": "claude-opus-5-5"
}
```
Public scope: `source` for passages carries `{kind: "passage", passage_id, source_name, publisher,
url, accessed, section_title}`; `meeting` is `null`.

`meeting.status` ∈ `scheduled` · `none` · `unknown_case` · `unavailable` (MCP call failed or
timed out; `display` says the meeting could not be retrieved).

**Errors**

| HTTP | code | When |
|---|---|---|
| 401 | `not_authenticated` | no or expired session (001) |
| 403 | `forbidden` | no permission, or lawyer not assigned to the case (audited `denied`) |
| 404 | `case_not_found` | unknown case id |
| 422 | `validation_error` | empty / too long question, bad scope |
| 503 | `assistant_disabled` | no LLM key configured |
| 502 | `assistant_failed` | LLM error, timeout, refusal, truncated or invalid output (fail closed; audited `failure`) |

## GET /api/cases *(added 2026-12-13, US6)*

Cases the current user may read (`case.read`): partner → all, lawyer → assigned, admin → `[]`.

**200**
```json
[ { "case_id": "A-101", "title": "...", "assigned_lawyers": ["שי חדד"], "documents": 3 } ]
```
`assigned_lawyers`: full names of the users whose usernames are listed in the registry (the
username itself when no such user exists).

## GET /api/cases/{case_id} *(added 2026-12-13, US6)*

**200**
```json
{
  "case_id": "A-101", "title": "...", "assigned_lawyers": ["שי חדד"],
  "documents": [
    { "doc_id": "A-101-addendum", "name": "...", "type": "addendum", "version": "1.0",
      "signature_status": "signed",
      "sections": [ { "passage_id": "A-101-addendum#p1-s2", "page": 1, "section": "2",
                      "title": "...", "text": "...", "standing": "governing",
                      "superseded_by": null } ] }
  ],
  "meeting": { "status": "scheduled", "display": "12.05.2030 10:00 (שעון ישראל)",
               "source": "mcp:get_next_meeting", "...": "..." }
}
```
Documents are ordered contract → addendum → draft; sections by page, then section. `meeting` is
the live MCP result (`unavailable` when the call fails).

| HTTP | code | When |
|---|---|---|
| 401 | `not_authenticated` | no session |
| 403 | `forbidden` | admin, or lawyer not assigned (audited `denied`) |
| 404 | `case_not_found` | unknown case id |
| 503 | `kb_index_missing` | the index was not built |
