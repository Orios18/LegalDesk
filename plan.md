> Submission copy of [`specs/002-case-qa-assistant/plan.md`](specs/002-case-qa-assistant/plan.md). Edit the original, then copy it here. Feature 001 (sign-in, roles, audit) is specified in [`specs/001-foundation/`](specs/001-foundation/).

# Implementation Plan: Case Q&A Assistant

**Branch**: `002-case-assistant` | **Date**: 2026-12-13 | **Spec**: [spec.md](specs/002-case-qa-assistant/spec.md)

**Input**: Feature specification from `specs/002-case-qa-assistant/spec.md`

## Summary

A signed-in lawyer picks one scope (an assigned mock case, or the public-sources collection) and
asks a Hebrew question. The backend retrieves passages **from that scope only** (filter, then
rank), annotates each case passage with its legal standing (governing / superseded / not binding)
from document metadata, and, for case questions, calls the MCP tool `get_next_meeting(case_id)`
on our own MCP server at question time. Claude writes a structured JSON answer whose every part
points to a passage id or to the meeting, with a verbatim quote. The server verifies each quote
against its source before returning; unverified parts are flagged. The UI shows the answer, a
source badge per part, a "not found" list, and the retrieved passages.

The knowledge base is committed Markdown with JSON front matter and page/section markers; an
explicit indexer builds a passage index file. Meetings live in a mock case-management JSON file
that the MCP server reads on every call, so a meeting change needs no re-indexing.

## Technical Context

**Language/Version**: Python 3.12 (backend, MCP server); TypeScript 5 / React 19 (frontend)

**Primary Dependencies**: existing FastAPI, SQLAlchemy 2.0, Alembic, pydantic-settings; new
`anthropic` (official Claude SDK, 2.x), `mcp` (official MCP Python SDK, 2.x) and `tzdata`. No new
frontend dependencies. See [research.md](specs/002-case-qa-assistant/research.md) R1–R3, R7.

**Storage**: PostgreSQL (existing: users, sessions, audit). Knowledge base, mock case registry and
mock meetings are committed files under `data/`; the passage index is a generated JSON file
(`data/index/kb_index.json`, git-ignored, built by an explicit command).

**Testing**: pytest (backend unit, integration, contract), vitest (frontend), plus an acceptance
runner that executes the seven brief tests against real Claude and the real MCP server and writes
`test-results.md`.

**Target Platform**: local development on Windows 11 / any OS with Docker, Python 3.12 + uv,
Node 20+. This machine's Application Control blocks some native binaries: new dependencies MUST
import in pure-Python mode (verified for `mcp` and `anthropic`, research R1).

**Project Type**: web application (React SPA + FastAPI) plus one MCP server process.

**Performance Goals**: a sourced answer in under 30 s (SC-009); MCP lookup ~0.6 s per question
(measured, research R2); retrieval over a few dozen passages is instantaneous.

**Constraints**: answers only from retrieved passages and the MCP lookup; case filter before
ranking; fail closed on LLM failure; no secrets in the repo; Hebrew RTL UI.

**Scale/Scope**: 2 mock cases, 4 case documents, 2 public sources (~20–40 passages); 3 demo users;
1 MCP tool; 7 acceptance tests.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-checked after Phase 1 design (below).*

Constitution v2.0.0.

| Principle / invariant | How this feature complies | Test that tries to break it |
|---|---|---|
| I. Server-side invariants | Scope filter, access, verification and precedence all run in the backend; the UI only renders. | API tests call `/api/assistant/ask` directly. |
| I2 / V. Sourced answers only | Every part carries a passage id or `meeting` plus a quote; server verifies verbatim (normalized); default unverified; unverified flagged in UI. Model memory is not a source: the prompt forbids it and a part whose source id is unknown is rejected (moved to `not_found`). | `test_verification.py` (invented quote → unverified; unknown passage id → rejected). |
| I8 / V. Case isolation | `retrieve(scope, q)` filters passages by `case_id` **before** BM25 scoring; only the filtered list reaches the LLM. | `test_retrieval.py::test_case_filter_before_ranking`; acceptance test 5. |
| V. Precedence | `standing` computed from metadata: unsigned → `not_binding`; section overridden by a signed document → `superseded`; else `governing`. Recency is never used. | `test_precedence.py` (a newer unsigned draft is never governing). |
| V. LLM has no tools | Claude is called without tools; the backend calls MCP before calling Claude and passes the meeting as data. | `test_llm.py::test_request_has_no_tools_and_uses_the_schema` asserts the request has no `tools`. |
| II. Fail closed | LLM error / timeout / refusal / invalid JSON → 502 `assistant_failed`, no answer. MCP unreachable → the meeting part says "could not be retrieved"; never a guessed or cached value. | `test_llm.py` (refusal, max_tokens, API errors), `test_assistant_api.py` (502 on writer error or empty output), `test_assistant_scenarios.py::test_mcp_unavailable`. |
| III. One decision point | New actions `assistant.case_ask` (partner all; lawyer assigned) and `assistant.public_ask` (all roles) in the matrix; assignment checked by an Access rule against the mock case registry. | Contract tests per role incl. denied (admin on case, lawyer on unassigned case). |
| IV. Audit, same transaction | `assistant.ask` entry (who, scope, case id, counts, meeting status) written in the request transaction; never the question text. | `test_assistant_api.py::test_lawyer_asks_assigned_case` and `test_assistant_scenarios.py::test_combined_a101` check the entry and that it holds no question text. |
| I7. Assigned cases only | Registry lists assigned lawyer usernames; a lawyer on an unassigned case → 403. | Contract test with a registry fixture. |
| VI. Hebrew RTL | New page in Hebrew, RTL layout, strings in `i18n/he.ts`. | vitest render test. |
| VII. Simplicity | One extra process (the MCP server, allowed by v2.0.0), spawned per question over stdio, so no extra terminal. No vector DB, no embedding service. | — |
| Secrets | `ANTHROPIC_API_KEY` only in `.env` (git-ignored); `.env.example` has an empty placeholder. | Repo grep in quickstart. |

**Gate result**: PASS. Two deviations are recorded under Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/002-case-qa-assistant/
├── spec.md
├── plan.md              # this file
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/
│   ├── api.md           # /api/assistant/* endpoints
│   ├── mcp-tool.md      # get_next_meeting contract
│   ├── llm-answer.md    # structured answer schema + verification rules
│   └── access-matrix.md # delta to the 001 matrix
├── checklists/requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks)
```

Repository-root copies for the submission: `spec.md`, `plan.md` (copied from this folder; edit
here, then copy), plus `sources.md`, `test-results.md`, `README.md`.

### Source Code (repository root)

```text
data/
├── cases/registry.json            # mock case registry: case id, title, assigned lawyers
├── case_system/meetings.json      # mock case-management system: next meeting per case
├── kb/cases/A-101/*.md            # signed contract, signed addendum, unsigned draft
├── kb/cases/B-202/*.md            # separate contract
├── kb/public/*.md                 # public-sources passages (Kol Zchut, the law)
└── index/kb_index.json            # generated passage index (git-ignored)

backend/
├── app/
│   ├── case_system/               # mock case-management system (no DB, no app imports)
│   │   ├── store.py               # read/write meetings.json
│   │   ├── mcp_server.py          # MCP server: one tool, get_next_meeting
│   │   ├── set_meeting.py         # CLI to change a meeting in the mock data
│   │   ├── client.py              # how to spawn the server (shared by backend and CLI)
│   │   └── check_meeting.py       # tiny MCP client CLI to call the tool by hand
│   ├── modules/
│   │   ├── kb/
│   │   │   ├── documents.py       # parse Markdown + front matter into passages
│   │   │   ├── precedence.py      # standing: governing / superseded / not_binding
│   │   │   ├── index.py           # build/load kb_index.json (python -m app.modules.kb.index)
│   │   │   └── retrieval.py       # scope filter, then BM25 over char n-grams
│   │   ├── cases_registry/        # load registry.json; assignment lookup
│   │   └── assistant/
│   │       ├── meetings.py        # MCP client: call get_next_meeting over stdio
│   │       ├── llm.py             # AnswerWriter protocol, ClaudeWriter, FakeWriter
│   │       ├── verification.py    # verbatim quote check
│   │       └── service.py         # ask(): access → retrieve → MCP → LLM → verify → audit
│   └── api/assistant.py           # GET /api/assistant/scopes, POST /api/assistant/ask
├── scripts/run_acceptance.py      # runs the 7 brief tests, writes ../test-results.md
└── tests/
    ├── unit/                      # documents, precedence, retrieval, verification, store
    ├── integration/               # MCP round trip, assistant service with FakeWriter, API
    └── contract/                  # access matrix rows for the new actions

frontend/src/
├── pages/Assistant.tsx            # scope picker, question, answer, sources, passages
├── api/client.ts                  # + assistant calls
└── i18n/he.ts                     # + strings
```

**Structure Decision**: keep the existing web-application layout (`backend/`, `frontend/`) at the
repository root. Mock data lives in a top-level `data/` folder so that the backend and the MCP
server read the same files, and so a reviewer can see and edit the mock cases directly.

## Phases and Order of Work

Each step ends with the tests that prove it (spec FR / SC in brackets).

1. **Mock data and knowledge base** (FR-007, FR-010, FR-011): write the four case documents, the
   two public-source files, registry and meetings JSON; parser, indexer, precedence. *Proof*: unit
   tests parse every passage with all metadata; the A-101 addendum is `governing`, contract §4 is
   `superseded`, the draft is `not_binding`.
2. **Retrieval** (FR-008): scope filter, then BM25. *Proof*: in A-101 a "90 days" query returns 0
   B-202 passages; the public scope returns only public passages.
3. **MCP server and client** (FR-012–FR-014): tool, store, `set_meeting`, stdio client. *Proof*:
   an integration test spawns the server, reads 12.05.2030 10:00, changes the JSON, reads
   14.05.2030 11:30 with the index file hash unchanged; B-202 returns `none`; an unknown case
   returns `unknown_case`.
4. **Answer writer and verification** (FR-002–FR-005, FR-017): ClaudeWriter with structured
   output, FakeWriter, verifier. *Proof*: unit tests for verified / unverified / unknown id / bad
   output → failure.
5. **Service, access, audit, API** (FR-001, FR-006, FR-015, FR-016, FR-018). *Proof*: per-role API
   tests, audit test, fail-closed tests.
6. **Frontend page** (FR-001, FR-003, FR-006). *Proof*: vitest render test; manual RTL check.
7. **Acceptance runner and root deliverables** (FR-019, SC-001–SC-007, SC-010): run the seven
   tests against real Claude + MCP, write `test-results.md`; root `README.md`, `spec.md`,
   `plan.md`, `sources.md`.

## Post-Design Constitution Re-check

Re-checked after writing data-model.md and contracts/: no new violations. The answer schema
(contracts/llm-answer.md) makes "a source per part" structural, the access delta
(contracts/access-matrix.md) keeps one decision point, and the MCP contract
(contracts/mcp-tool.md) is read only. **PASS.**

## Complexity Tracking

| Deviation | Why needed | Simpler alternative rejected because |
|---|---|---|
| Knowledge base, registry and meetings stored as files, not in PostgreSQL (VII: one database) | The brief asks for prepared Markdown documents and a mock external case-management system; the MCP server must read meeting data independently of the app database. Files are static mock data, not a second database. | Storing meetings in PostgreSQL would couple the "external" system to our DB and make the MCP server share DB credentials. |
| Lexical retrieval (BM25 over character n-grams) instead of embeddings | No embedding provider is configured (Claude has no embeddings endpoint), native ML wheels are blocked on this machine, and the corpus is ~30 passages. Character n-grams handle Hebrew prefixes (ה, ו, ב, ל, ש). | An embedding model would add a second paid key or a blocked native dependency for no measurable gain at this size. |
