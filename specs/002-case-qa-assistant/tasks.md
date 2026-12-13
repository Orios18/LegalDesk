# Tasks: Case Q&A Assistant

**Input**: Design documents from `specs/002-case-qa-assistant/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: requested. The spec requires the seven acceptance tests (FR-019) and the constitution
requires a breaking test per invariant and per-role access tests.

**Organization**: grouped by user story. Most of the pipeline (knowledge base, retrieval, MCP,
answer writer, verification, service, API) is shared by every story and therefore sits in Phase 2.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on unfinished tasks)
- **[Story]**: US1–US5 from spec.md

## Path Conventions

Repository root holds `backend/`, `frontend/`, `data/`. Backend commands run from `backend/` with
`DISABLE_SQLALCHEMY_CEXT_RUNTIME=1` and `uv run python -m ...` (README Windows note).

---

## Phase 1: Setup (Shared Infrastructure)

- [x] T001 Add `anthropic>=2.20,<3`, `mcp>=2.3,<3` and `tzdata` to `backend/pyproject.toml`, run `uv sync`, and confirm imports in pure-Python mode (research R1)
- [x] T002 [P] Add settings `anthropic_api_key` (default ""), `assistant_model` (default `claude-opus-5-5`), `assistant_enabled` (default: true only when a key is set), `assistant_timeout_seconds` (60), `mcp_timeout_seconds` (10), `data_dir` (repo-root `data/`) in `backend/app/config.py`; add the empty `ANTHROPIC_API_KEY=` placeholder and comments to `.env.example`
- [x] T003 [P] Create the `data/` tree (`cases/`, `case_system/`, `kb/cases/A-101/`, `kb/cases/B-202/`, `kb/public/`, `index/`) and add `data/index/` to `.gitignore`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: the full question pipeline. No user story can be demonstrated before this phase is done.

### Mock data

- [x] T004 [P] Write `data/cases/registry.json` with A-101 and B-202, fictional Hebrew titles, `lawyer` assigned to both (data-model.md Case.case_id, Case.title, Case.assigned_lawyers)
- [x] T005 [P] Write `data/case_system/meetings.json`: A-101 `2030-05-12T10:00` Asia/Jerusalem, B-202 `null` (data-model.md Meeting)
- [x] T006 [P] Write the A-101 documents in `data/kb/cases/A-101/`: `contract-signed.md` (signed, p.2 s.4 "תקופת ההודעה המוקדמת היא 30 ימים"), `addendum-signed.md` (signed, p.1 s.2 amends contract s.4 to 45 days and prevails on conflict; `overrides: [{doc_id: A-101-contract, section: "4"}]`), `draft-old.md` (unsigned draft, p.2 s.4 60 days). Each file has several realistic sections on its pages and no payment-terms clause (data-model.md Case document.case_id, .doc_id, .name, .type, .version, .signature_status, .effective_date, .overrides)
- [x] T007 [P] Write `data/kb/cases/B-202/contract.md` (signed, p.1 s.4 "תקופת ההודעה המוקדמת היא 90 ימים") with the same front matter fields (data-model.md Case document.*)

### Knowledge base

- [x] T008 [P] Unit tests for the parser in `backend/tests/unit/test_kb_documents.py`: every passage gets page, section, section title, and all document metadata; front matter `case_id` must equal its folder; bad front matter raises
- [x] T009 Implement `backend/app/modules/kb/documents.py`: parse JSON front matter, `<!-- page: N -->` and `## סעיף N:` markers (case), `## heading` sections (public) into passages with `passage_id` formats from data-model.md Passage.passage_id
- [x] T010 [P] Unit tests for standing in `backend/tests/unit/test_precedence.py`: addendum s.2 `governing`, contract s.4 `superseded` with `superseded_by` = addendum passage, draft `not_binding`, an unsigned document's `overrides` ignored, a newer unsigned draft never `governing` (data-model.md Passage.standing, Passage.superseded_by)
- [x] T011 Implement `backend/app/modules/kb/precedence.py` per data-model.md "Standing rules"
- [x] T012 Implement `backend/app/modules/kb/index.py`: build `data/index/kb_index.json` (passages + `built_at` + source content hash) and load it; CLI `python -m app.modules.kb.index` prints counts; loading never rebuilds implicitly
- [x] T013 [P] Unit tests for retrieval in `backend/tests/unit/test_retrieval.py`: normalization (niqqud, final letters), Hebrew prefix match ("ההודעה" finds "הודעה"), filter by scope before scoring (a B-202 passage with the highest raw score never appears in an A-101 result), counterpart expansion adds the overriding passage, public scope returns only public passages, score-0 query returns nothing
- [x] T014 Implement `backend/app/modules/kb/retrieval.py`: `retrieve(scope, question, k=4)` = filter → BM25 over char trigrams + words → top k with score > 0 → add counterparts in the same case (research R4)

### Case registry and access

- [x] T015 [P] Implement `backend/app/modules/cases_registry/__init__.py`: load `registry.json`, `get_case(case_id)`, `cases_for(user)` (data-model.md Case.assigned_lawyers)
- [x] T016 Add `ASSISTANT_CASE_ASK` (`{P: ALL, L: ASSIGNED}`) and `ASSISTANT_PUBLIC_ASK` (everyone) to `backend/app/modules/access/matrix.py`, and a rule in `backend/app/modules/access/rules.py` that resolves the lawyer `assigned_cases` scope against the registry for resource type `case` (contracts/access-matrix.md)
- [x] T017 [P] Contract tests in `backend/tests/contract/test_assistant_access.py`: partner any case allowed; lawyer assigned case allowed, unassigned case (registry fixture) denied; admin case denied; all three roles allowed public; update `backend/tests/contract/test_access_matrix.py` for the new rows

### MCP server and client

- [x] T018 [P] Implement `backend/app/case_system/store.py`: read `meetings.json` fresh on every call, write atomically; build the tool result with `zoneinfo` offset and the `display` text (contracts/mcp-tool.md; data-model.md Meeting)
- [x] T019 Implement `backend/app/case_system/mcp_server.py` with `MCPServer("legaldesk-case-system")` and the single tool `get_next_meeting(case_id)`; the module imports nothing from the app's DB code (research R2)
- [x] T020 [P] Implement `backend/app/case_system/set_meeting.py` (CLI: `<case_id> <YYYY-MM-DDTHH:MM>` or `--none`) and `backend/app/case_system/check_meeting.py` (tiny MCP client CLI printing the tool result)
- [x] T021 Implement `backend/app/modules/assistant/meetings.py`: `get_next_meeting(case_id)` via `mcp.Client(StdioServerParameters(command=sys.executable, args=["-m", "app.case_system.mcp_server"], cwd=backend))`, timeout `mcp_timeout_seconds`, any error → `status = "unavailable"`
- [x] T022 [P] Integration test `backend/tests/integration/test_mcp_meetings.py`: spawn the real server against a temp `meetings.json`; A-101 scheduled with `+03:00` offset; B-202 `none`; unknown `unknown_case`; tool list contains only `get_next_meeting`; bad server command → `unavailable`

### Answer writer and verification

- [x] T023 [P] Unit tests in `backend/tests/unit/test_verification.py`: exact quote verified; quote with different punctuation/whitespace verified; invented quote unverified; passage id not in the sent set → part dropped with a `not_found` note; meeting part verified against `display`; meeting part in public scope rejected (contracts/llm-answer.md)
- [x] T024 Implement `backend/app/modules/assistant/verification.py` per contracts/llm-answer.md "Server-side handling"
- [x] T025 Implement `backend/app/modules/assistant/llm.py`: `AnswerWriter` protocol, Pydantic `RawAnswer` schema, prompt builder (system prompt + data blocks), `ClaudeWriter` using `client.messages.parse(..., output_format=RawAnswer)` with stop-reason and typed-error handling (research R3; enable the server-side refusal fallback only if the SDK accepts it with structured output), and a scriptable `FakeWriter` that records the request it received
- [x] T026 Implement `backend/app/modules/assistant/service.py`: `ask(db, user, scope, question)` = access check → retrieve → (case) MCP meeting → writer → verify → audit `assistant.ask` in the request transaction (data-model.md Audit entry) → `Answer`; disabled → `AssistantDisabled`; writer failure → audit `failure` separately and raise `AssistantFailed`
- [x] T027 Implement `backend/app/api/assistant.py` (`GET /api/assistant/scopes`, `POST /api/assistant/ask`, validation and error codes per contracts/api.md) and register it in `ROUTERS` in `backend/app/main.py`
- [x] T028 [P] Integration tests in `backend/tests/integration/test_assistant_api.py`: per-role allow/deny, 422 on empty and 1001-char questions, 404 unknown case, 503 when disabled, 502 when the writer raises or returns bad output, audit entry written with counts and without question text, writer receives no tools

**Checkpoint**: the pipeline answers with FakeWriter end to end; all pytest suites green.

---

## Phase 3: User Story 1 - Ask about a case and get a sourced answer (Priority: P1) 🎯 MVP

**Goal**: the combined A-101 question returns 45 days (addendum p.1 s.2) plus the meeting from MCP, with sources and retrieved passages visible.

**Independent Test**: sign in as `lawyer`, scope A-101, ask the combined question; check parts, sources, verified flags and retrieved passages.

### Tests for User Story 1

- [x] T029 [P] [US1] Service test in `backend/tests/integration/test_assistant_scenarios.py::test_combined_a101`: real index + real MCP + FakeWriter scripted with the expected parts; asserts the addendum passage and the contract s.4 passage are both retrieved with correct standing, the meeting part is verified against MCP `display`, and the answer carries both sources
- [x] T030 [P] [US1] Frontend test `frontend/src/pages/Assistant.test.tsx`: renders scope picker, submits, shows parts with source badges, an "unverified" flag for an unverified part, and the retrieved-passages panel

### Implementation for User Story 1

- [x] T031 [US1] Add assistant API calls and types to `frontend/src/api/client.ts` (contracts/api.md)
- [x] T032 [US1] Build `frontend/src/pages/Assistant.tsx`: scope picker (cases + "מקורות ציבוריים"), question box with length limit, answer parts with source badge (document · version · signed/unsigned · page · section, or "מערכת התיקים (MCP)"), unverified flag, `not_found` list, collapsible retrieved passages with full metadata and standing, disabled state when `enabled` is false; Hebrew strings in `frontend/src/i18n/he.ts`
- [x] T033 [US1] Add the route and a nav link in `frontend/src/App.tsx` and `frontend/src/pages/Home.tsx`, guarded by `RequirePermission` for either assistant action; RTL styles in `frontend/src/styles/base.css`

**Checkpoint**: US1 demo works in the browser with a real key.

---

## Phase 4: User Story 2 - Meeting changes are picked up live (Priority: P1)

**Goal**: after `set_meeting A-101 2030-05-14T11:30`, the next answer shows the new time with no re-indexing and the same contract source.

**Independent Test**: ask, change the meeting with the CLI, ask again; compare answers and the index file hash.

- [x] T034 [P] [US2] Scenario test `test_assistant_scenarios.py::test_meeting_update_without_reindex`: hash and mtime of `kb_index.json` before; change temp `meetings.json` via `set_meeting`; ask again; meeting `display` = "14.05.2030 11:30 (שעון ישראל)"; addendum passage still cited; hash and mtime unchanged
- [x] T035 [US2] Make sure the service never caches meeting results (one MCP call per case question) and add a log line with the call duration in `backend/app/modules/assistant/meetings.py`

---

## Phase 5: User Story 3 - Partial and missing information is stated, not guessed (Priority: P1)

**Goal**: B-202 answers 90 days and states "no meeting scheduled"; payment-terms question states "no source found"; MCP failure is stated.

**Independent Test**: ask the combined question on B-202 and a payment question on A-101.

- [x] T036 [P] [US3] Scenario tests in `test_assistant_scenarios.py`: `test_b202_partial` (MCP `none` reaches the writer as "אין פגישה מתוכננת בתיק זה"; no date in any part), `test_no_source_payment_terms` (no part cites a passage for payment; `not_found` non-empty), `test_mcp_unavailable` (document part still answered, meeting `unavailable`)
- [x] T037 [US3] Strengthen the system prompt in `backend/app/modules/assistant/llm.py` for missing information (state what was not found, answer the rest, never guess a date or clause) and for the `none` / `unavailable` meeting states

---

## Phase 6: User Story 4 - Cases never leak into each other (Priority: P1)

**Goal**: in A-101, no B-202 passage is retrieved or sent, even when the question mentions 90 days; passages are visible.

**Independent Test**: in A-101 ask "האם תקופת ההודעה המוקדמת היא 90 ימים?" and inspect retrieved passages.

- [x] T038 [P] [US4] Scenario test `test_assistant_scenarios.py::test_case_isolation_90_days`: every passage in `retrieved` and in the FakeWriter's recorded request has `case_id == "A-101"`
- [x] T039 [US4] Add a defensive assertion in `backend/app/modules/assistant/service.py` that every passage sent to the writer matches the request scope (raise → 500, never send)

---

## Phase 7: User Story 5 - Ask the public-sources collection (Priority: P2)

**Goal**: public questions are answered from the two public sources with link and passage, or "not enough information".

**Independent Test**: public scope, one covered and one uncovered question.

- [x] T040 [US5] Fetch and store verbatim passages in `data/kb/public/kolzchut-notice.md` (Kol Zchut, "הודעה מוקדמת לפיטורים") and `data/kb/public/law-advance-notice.md` (חוק הודעה מוקדמת לפיטורים ולהתפטרות, he.wikisource.org), with front matter per data-model.md Public source.source_id, .name, .publisher, .url, .accessed
- [x] T041 [P] [US5] Write `sources.md` at the repository root: for each source name, publisher, link, access date, what was copied, license note and retrieval instructions (FR-011)
- [x] T042 [P] [US5] Scenario tests `test_assistant_scenarios.py::test_public_answer` and `::test_public_not_covered`: public scope retrieves only public passages; source fields include `url`; meeting is `null`; no MCP call is made
- [x] T043 [US5] Show public-source badges (name · publisher · link) in `frontend/src/pages/Assistant.tsx`

---

## Phase 8: Polish & Cross-Cutting Concerns

- [x] T044 Write `backend/scripts/run_acceptance.py`: runs the seven tests through the service with real ClaudeWriter and MCP (as the `lawyer` user), rule-checks each result (research R9), restores the meeting, and writes `test-results.md` at the repository root with question, expected, actual answer, sources, retrieved passages (test 5), pass/fail, run date and model
- [ ] T045 Run the acceptance script with a real key, review failures, fix prompt/retrieval issues, re-run, and commit `test-results.md` including any remaining failures
- [x] T046 [P] Rewrite the root `README.md` (short description, architecture, install, run from a clean clone incl. the index build and Claude credentials, demo script for the seven tests, Windows notes, links to spec.md, plan.md, sources.md, test-results.md)
- [x] T047 [P] Make `backend/scripts/dev.ps1` build the KB index; update `docs/design-doc.md` section 18 (build order) to match constitution v2.0.0
- [x] T048 Re-copy `specs/002-case-qa-assistant/spec.md` and `plan.md` to the root if they changed; run the full backend and frontend test suites and the quickstart checks (including `git grep "sk-ant-"`)

---

## Phase 9: User Story 6 - Browse my cases (Priority: P2, added 2026-12-13)

**Goal**: a cases page and a case page showing documents, sections with standing, and the live meeting.

- [x] T049 [US6] Set `case.read` to `{P: ALL, L: ASSIGNED}` in `backend/app/modules/access/matrix.py` and add it to the case actions in `backend/app/modules/access/rules.py` (contracts/access-matrix.md)
- [x] T050 [US6] Implement `backend/app/modules/cases_registry/overview.py` (list and detail from the registry, the index and the MCP lookup) and `backend/app/api/cases.py` (`GET /api/cases`, `GET /api/cases/{case_id}`), registered in `ROUTERS`
- [x] T051 [P] [US6] Integration tests `backend/tests/integration/test_cases_api.py`: list per role, A-101 detail (3 documents, contract s.4 superseded by addendum s.2, draft not binding, meeting from MCP), 403 for admin and unassigned lawyer, 404 unknown case
- [x] T052 [US6] Frontend `frontend/src/pages/Cases.tsx` and `frontend/src/pages/Case.tsx`, nav link, routes guarded by `case.read`, "ask about this case" opening `/assistant?case=<id>`; Hebrew strings in `he.ts`
- [x] T053 [P] [US6] Frontend test `frontend/tests/Cases.test.tsx`
- [x] T054 [US6] Seed users renamed to the team members (FR-029 amendment); README and root `spec.md` updated

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup (Phase 1) → Foundational (Phase 2) → user stories (Phases 3–7) → Polish (Phase 8).
- T009 before T011–T014; T018 before T019–T022; T024–T025 before T026; T026 before T027–T028.

### User Story Dependencies

- US1 needs only Phase 2. US2, US3 and US4 reuse the Phase 2 pipeline and can run in any order
  after it (their tests use the same scenario file, so edit it sequentially). US5 needs T040 data
  plus Phase 2. The acceptance runner (T044) needs all stories.

### Within Each User Story

Tests first (they fail against missing data or prompt rules), then implementation, then the
checkpoint.

### Parallel Opportunities

- Phase 1: T002 and T003.
- Phase 2: mock data T004–T007 together; test files T008, T010, T013, T017, T022, T023 can be
  written in parallel with their siblings; T015 and T018 are independent of the KB tasks.
- Stories: US5 data and `sources.md` (T040, T041) can be done while US1 frontend is built.

## Parallel Example: User Story 1

```text
Task: "T029 service scenario test test_combined_a101 in backend/tests/integration/test_assistant_scenarios.py"
Task: "T030 frontend test in frontend/src/pages/Assistant.test.tsx"
```

## Implementation Strategy

### MVP First (User Story 1 Only)

Phases 1–2, then US1: the combined A-101 question works in the browser with sources. Stop and
demo.

### Incremental Delivery

US2 (live meeting) → US3 (missing info) → US4 (isolation evidence) → US5 (public sources) →
acceptance runner and root documents.

### Parallel Team Strategy

Three people: one on knowledge base + retrieval (T006–T014, T040), one on MCP (T018–T022, T034),
one on frontend (T030–T033, T043); answer writer and service (T023–T028) by whoever finishes first.

## Notes

- Commit after each phase; spec and plan were committed before any code (constitution).
- Never commit `.env` or a key; the acceptance run uses the local `.env`.
