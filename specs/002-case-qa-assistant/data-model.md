# Data Model: Case Q&A Assistant (002)

No new database tables. Feature 001 tables (users, sessions, audit_entries) are reused; the audit
gains a new action value. Everything else is committed files under `data/` (plan, Complexity
Tracking).

## Case (`data/cases/registry.json`)

| Field | Type | Rules |
|---|---|---|
| case_id | string | `^[A-Z]-\d{3}$`, unique (A-101, B-202) |
| title | string | Hebrew display title, fictional |
| assigned_lawyers | list[string] | usernames from `users`; drives I7 for the lawyer role |

## Case document (front matter of `data/kb/cases/<case_id>/*.md`)

JSON block between the first two `---` lines.

| Field | Type | Rules |
|---|---|---|
| case_id | string | must equal the folder name |
| doc_id | string | unique across the KB, e.g. `A-101-addendum` |
| name | string | Hebrew display name, e.g. "נספח להסכם העבודה" |
| type | enum | `contract` · `addendum` · `draft` |
| version | string | e.g. "1.0", "טיוטה 0.3" |
| signature_status | enum | `signed` · `unsigned` |
| effective_date | date \| null | informational only; never used for precedence |
| overrides | list[{doc_id, section}] | sections this document amends and prevails over; only honored when `signature_status = signed` |

Body: `<!-- page: N -->` markers start pages; `## סעיף N: title` headings start sections.

## Public source (front matter of `data/kb/public/*.md`)

| Field | Type | Rules |
|---|---|---|
| source_id | string | unique, e.g. `kolzchut-notice` |
| name | string | page or law title |
| publisher | string | e.g. "כל זכות", "ויקיטקסט (נוסח החוק)" |
| url | string | https link |
| accessed | date | ISO date the text was copied |

Body sections: `## <heading as on the source page>`; no page markers (web pages).

## Passage (generated; `data/index/kb_index.json`)

| Field | Type | Notes |
|---|---|---|
| passage_id | string | case: `{doc_id}#p{page}-s{section}`; public: `{source_id}#{n}` |
| collection | enum | `case` · `public` (never mixed in one answer) |
| case_id | string \| null | null for public |
| doc_id / source_id | string | parent document |
| doc_name, doc_type, version, signature_status | | copied from the document (case only) |
| page, section, section_title | int, string, string | case: from markers |
| url, publisher, accessed | | public only |
| text | string | section text, verbatim |
| standing | enum | case only: `governing` · `superseded` · `not_binding` |
| superseded_by | string \| null | passage_id of the overriding section |
| tokens | — | not stored; n-grams computed at load |

Index file also stores `built_at` and a content hash of the source files. Rebuild only with
`python -m app.modules.kb.index`.

### Standing rules (precedence)

1. `signature_status = unsigned` → `not_binding` (whatever its date or version).
2. Else, if a **signed** document lists `{doc_id, section}` of this passage in `overrides` →
   `superseded`, `superseded_by` = that document's passage for the same section number (or its
   first passage naming the section).
3. Else → `governing`.

## Meeting (`data/case_system/meetings.json`; read only by the MCP server)

```json
{ "A-101": { "start": "2030-05-12T10:00", "timezone": "Asia/Jerusalem" }, "B-202": null }
```

Tool result states: `scheduled` (with `start` ISO-8601 with offset, `timezone`, `display`), `none`
(case known, no meeting), `unknown_case`. Written only by `set_meeting` (CLI), never by the tool.

## Answer (API response; not stored)

| Field | Type | Notes |
|---|---|---|
| scope | {kind: case\|public, case_id?} | echo of the request |
| parts | list[AnswerPart] | ordered |
| not_found | list[string] | Hebrew statements of what had no source |
| meeting | MeetingResult \| null | case scope only; includes `source: "mcp:get_next_meeting"` |
| retrieved | list[Passage display] | every passage sent to the model, in rank order |
| model | string | e.g. `claude-opus-5-5` |

**AnswerPart**: `text`, `source` (`{kind: "passage", passage_id, ...display fields}` or `{kind:
"meeting"}`), `quote`, `verified: bool`. Default `verified = false`; set true only by
verification.

## Audit entry (existing table, new action)

`action = "assistant.ask"`, `target_type = "case" | "public"`, `target_id = case_id | null`,
`details = {retrieved: int, meeting_status: str | null, verified_parts: int, total_parts: int}`.
Never the question text, answer or passage text. Outcome `failure` is recorded (separately) when
the LLM step fails; `denied` by the existing access path.
