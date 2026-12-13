# Research: Case Q&A Assistant (002)

All Technical Context unknowns are resolved below. Format: Decision / Rationale / Alternatives.

## R1. Dependencies install and import on this machine

- **Decision**: add `anthropic` (2.20.0 at time of writing) and `mcp` (2.3.0) to the backend.
- **Rationale**: verified on 2026-12-13 in a scratch venv on this machine: both install, import,
  and an MCP stdio round trip succeeds, despite the Application Control policy that blocks some
  native binaries (see README notes on SQLAlchemy and Rollup).
- **Alternatives**: raw HTTP to the Claude API (rejected: the project language has an official
  SDK); a hand-written MCP JSON-RPC server (rejected: the brief grades real MCP use; the official
  SDK is the reference implementation).

## R2. MCP transport and SDK version

- **Decision**: MCP Python SDK 2.x. Server: `MCPServer("legaldesk-case-system")` with one
  `@mcp.tool()` `get_next_meeting(case_id: str)`, run with `mcp.run()` (stdio). Client:
  `mcp.Client(StdioServerParameters(command=sys.executable, args=["-m",
  "app.case_system.mcp_server"]))`, then `call_tool("get_next_meeting", {"case_id": ...})`. The
  backend spawns the server once per question.
- **Rationale**: measured ~0.6 s for spawn + initialize + list + call on this machine. Spawning per
  question guarantees the meeting is read fresh (no long-lived cache) and needs no extra terminal
  for teammates. SDK 2.x renamed `FastMCP` to `MCPServer` (`mcp.server.mcpserver`); v1 imports
  fail, so code targets 2.x and the dependency is pinned `mcp>=2.3,<3`.
- **Alternatives**: Streamable HTTP server as a long-running process (rejected for the MVP: a
  third terminal to start; still possible later because the server code is transport-agnostic);
  calling the MCP tool from Claude via the API's MCP connector (rejected: constitution V says the
  LLM has no tools, and the connector needs a public URL).

## R3. Claude call shape

- **Decision**: `anthropic.Anthropic(api_key=settings.anthropic_api_key)` and
  `client.messages.parse(model="claude-opus-5-5", max_tokens=16000, system=..., messages=[...],
  output_format=AnswerModel)`; read `response.parsed_output`. Check `stop_reason` first:
  `refusal` or `max_tokens` → failure (fail closed). Typed SDK errors (`APIConnectionError`,
  `RateLimitError`, `APIStatusError`, ...) → failure. No tools are sent. Adaptive thinking is the
  model default; effort left at the model default (`medium`).
- **Rationale**: structured outputs guarantee schema-valid JSON, which matches constitution V's
  "strict JSON" rule; the Pydantic model doubles as the validator. Model per project default
  (Claude Opus 5.5).
- **Refusal fallback**: the Claude API guidance enables server-side refusal fallbacks by default
  for this model. Implementation enables it if the installed SDK accepts it together with
  structured output; otherwise a refusal is a fail-closed error. Decision recorded in the code.
- **Alternatives**: free-text answer with regex-parsed citations (rejected: not strict, hard to
  verify); Claude's built-in document citations feature (rejected: incompatible with structured
  output, and we need our own passage ids and metadata).

## R4. Retrieval without embeddings

- **Decision**: BM25 (k1=1.5, b=0.75) over character trigrams of normalized text (niqqud and
  punctuation removed, final letters folded: ך→כ, ם→מ, ן→נ, ף→פ, ץ→צ), plus whole-word tokens.
  Steps: (1) filter passages to the scope (one `case_id`, or `public`), (2) score, (3) take top 4
  with score > 0, (4) add the "counterpart" passages that override or are overridden by a
  retrieved passage in the same case, so precedence is visible to the model.
- **Rationale**: tiny corpus, Hebrew prefixes defeat whole-word matching, no extra service. Filter
  first makes leakage structurally impossible (I8), not just unlikely.
- **Alternatives**: PostgreSQL full-text search (no Hebrew stemmer; `simple` config fails on
  prefixes); `pg_trgm` (works, but couples a file-based KB to the DB); embeddings (see plan
  Complexity Tracking).

## R5. Document format and precedence

- **Decision**: Markdown files with a JSON front-matter block between `---` lines (case_id,
  doc_id, name, type, version, signature_status, effective_date, overrides). Pages are marked with
  `<!-- page: N -->`; sections with `## סעיף N: title`. One passage = one section on one page.
  Standing: unsigned → `not_binding`; a section named in a signed document's `overrides` →
  `superseded` (by that document/section); otherwise `governing`.
- **Rationale**: JSON front matter needs no YAML dependency. Override facts come from the
  addendum's own text ("in case of conflict, this provision prevails"), encoded once in metadata
  and tested; the model also sees the passage text, so its answer and our annotation agree.
- **Alternatives**: let the model infer precedence alone (rejected: constitution V wants
  precedence by signature and override, testable without an LLM); precedence by `effective_date`
  (rejected: recency must not decide).

## R6. Public sources

- **Decision**: two sources, stored as short passages in `data/kb/public/`:
  1. Kol Zchut (כל זכות), "הודעה מוקדמת לפיטורים", kolzchut.org.il, last updated 20.01.2026.
  2. חוק הודעה מוקדמת לפיטורים ולהתפטרות, התשס"א-2001, the text on Hebrew Wikisource
     (he.wikisource.org). Israeli statutes are not subject to copyright (Copyright Act 2007, s. 6).
- **Rationale**: both are public and reliable (a public-interest rights guide and the statute
  itself), and both cover advance-notice periods, which matches the case questions. Passages are
  copied verbatim at implementation time and the access date is recorded in `sources.md`. Kol
  Zchut's license could not be confirmed from the page itself, so only short quoted passages are
  stored, each with its link, and `sources.md` gives retrieval instructions, as the brief allows.
- **Alternatives**: gov.il Ministry of Labor pages (fine as a third source if needed); law firm
  blogs (rejected: not neutral).

## R7. Meeting representation and time zone

- **Decision**: `meetings.json` maps case id → `{"start": "2030-05-12T10:00", "timezone":
  "Asia/Jerusalem"}` or `null`. The tool returns `{"case_id", "status": "scheduled"|"none"|
  "unknown_case", "start": ISO-8601 with offset, "timezone", "display": "12.05.2030 10:00
  (שעון ישראל)"}`. The offset is computed with `zoneinfo` (IDT +03:00 in May).
- **Rationale**: an explicit `none` state is required by the brief; `display` is the exact text the
  answer must quote, so the meeting part is verifiable like any passage. On Windows, `zoneinfo`
  needs the `tzdata` package; it is pure Python and added as a dependency.
- **Alternatives**: naive local time (rejected: brief requires a time zone).

## R8. Proving "no re-indexing" (acceptance test 2)

- **Decision**: the acceptance runner records the SHA-256 and mtime of `kb_index.json` before
  changing the meeting with `set_meeting`, asks again, and asserts the hash and mtime are unchanged
  while the meeting changed. The runner restores the original meeting afterwards.
- **Rationale**: observable evidence for the report rather than a claim.

## R9. Acceptance evidence

- **Decision**: `backend/scripts/run_acceptance.py` runs the seven tests through the service layer
  with the real ClaudeWriter and real MCP server, applies rule-based checks (expected numbers,
  cited passage ids, verified flags, absence of B-202 passages, presence of "not found"), and
  writes `test-results.md` (question, expected, actual answer, retrieved passages, pass/fail,
  failures included). Deterministic versions of the same scenarios run in pytest with
  FakeWriter so CI-style runs need no key.
- **Rationale**: the brief requires actual results, including failed tests; LLM output varies, so
  the report is generated from a real run and committed.
