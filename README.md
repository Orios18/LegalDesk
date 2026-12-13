# LegalDesk: Case Q&A Assistant

A lawyer at a labor-law firm signs in, picks **one case** (or the public-sources collection) and asks
a question in Hebrew. The answer is built only from that case's documents and from the firm's
case-management system, and every part of it shows where it came from: document, version,
signature status, page and section, or the live meeting lookup. Parts whose quote cannot be found
in the cited source are flagged, and anything the sources do not cover is stated as "not found"
instead of guessed.

Course project (Kinneret), built with Spec-Driven Development (Spec Kit): RAG over the case
documents + a real MCP server for the case-management system.
All cases, clients and documents are fictional; the three demo users carry the team members' names.

| Submission file | What it is |
|---|---|
| [`spec.md`](spec.md) | Feature specification (copy of `specs/002-case-qa-assistant/spec.md`) |
| [`plan.md`](plan.md) | Implementation plan (copy of `specs/002-case-qa-assistant/plan.md`) |
| [`sources.md`](sources.md) | The public sources: names, links, access dates, licenses |
| [`test-results.md`](test-results.md) | Actual results of the seven acceptance tests, including failures |

**Stack:** Python 3.12 (FastAPI) · React + TypeScript · PostgreSQL · Claude API (`claude-opus-5-5`)
· MCP Python SDK · Hebrew UI (RTL)

## Architecture

```text
Browser (React, RTL)
   │  POST /api/assistant/ask {scope, question}
   ▼
FastAPI ── Access (who may ask about which case) ── Audit (every question, same transaction)
   │
   ├─ 1. Retrieval (RAG)       data/index/kb_index.json
   │     filter by scope FIRST (one case, or public) → BM25 over Hebrew-normalized trigrams
   │     → top passages + the passages linked to them by an override (contract §4 ↔ addendum §2)
   │
   ├─ 2. Meeting (case scope)  MCP client ──stdio──► MCP server "legaldesk-case-system"
   │     spawned per question, never cached              tool: get_next_meeting(case_id)
   │                                                     reads data/case_system/meetings.json
   │
   ├─ 3. Answer writing        Claude API, structured output, no tools
   │     sources are given as data blocks with full metadata and legal standing
   │
   └─ 4. Verification          each quote must occur in the passage that was actually sent
         (or in the MCP display text); otherwise the part is flagged "unverified"
```

- **Knowledge base**: `data/kb/cases/<case>/*.md` (contract, addendum, draft) with page markers
  and `## סעיף N` sections; `data/kb/public/*.md` (two public sources). One passage = one section
  on one page, with case, document name, type, version, signature status, page and section.
- **Precedence**: an unsigned document is `not_binding`; a section named in a **signed**
  document's `overrides` is `superseded`; everything else is `governing`. Dates never decide.
  So in A-101 the signed addendum (45 days) beats the signed contract (30) and the newer unsigned
  draft (60).
- **Case isolation**: the scope filter runs before ranking, so a B-202 passage can never reach an
  A-101 answer, however relevant it looks. The service also asserts this before calling the model.
- **Fail closed**: an API error, timeout, refusal, truncated or invalid output returns an error
  (502), never an unsourced answer. Without an API key the assistant is disabled and the rest of
  the app works.

Code map: `backend/app/modules/kb/` (parsing, precedence, index, retrieval) ·
`backend/app/case_system/` (MCP server, data, CLIs) · `backend/app/modules/assistant/` (MCP
client, Claude writer, verification, service) · `backend/app/api/assistant.py` · `backend/app/api/cases.py` ·
`frontend/src/pages/Assistant.tsx` · `frontend/src/pages/Cases.tsx`, `Case.tsx`. Feature 001 (sign-in, roles, audit) is in
`specs/001-foundation/`.

## Run from a clean clone

Prerequisites: Docker Desktop, Python 3.12 with [`uv`](https://docs.astral.sh/uv/), Node.js 20+,
and a Claude API key.

```powershell
git clone https://github.com/Orios18/LegalDesk.git; cd LegalDesk
powershell -File backend\scripts\dev.ps1   # creates .env, starts PostgreSQL, migrates, seeds users, builds the KB index
```

Then put your Claude API key in `.env` (never in `.env.example`, never committed):

```text
ANTHROPIC_API_KEY=sk-ant-...
```

Start the app in two terminals:

```powershell
cd backend; $env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'; uv run python -m uvicorn app.main:app --reload
cd frontend; npm install; npm run dev       # open http://localhost:5173
```

Demo users (named after the team; passwords are the `SEED_PASSWORD_*` values in `.env`):

| Username | Name | Role | Can see |
|---|---|---|---|
| `lawyer` | שי חדד | lawyer | both mock cases (assigned), public sources |
| `partner` | אורי אזוביב | managing partner | all cases, public sources, users, audit log |
| `admin` | עמית אמסלם | admin | users, public sources (no case access) |

Sign in as `lawyer` (demo password `lawyer-demo-pass`):
- **תיקים**: the cases you may access; open one to see its documents, every section with its
  page, section and legal standing (governing / superseded / not binding), and the next meeting
  read live from the case-management system (MCP). "שאלה לעוזר על תיק זה" opens the assistant on
  that case.
- **עוזר התיקים**: ask a question about one case or the public sources.

The KB index is rebuilt only on request, after changing files under `data/kb/`:
`cd backend; uv run python -m app.modules.kb.index`.

## Demo: the seven acceptance tests

In the app (as `lawyer`), or all at once with the real model and MCP server:

```powershell
cd backend; uv run python scripts/run_acceptance.py    # writes test-results.md at the repo root
```

| # | Scope | Question | Expected |
|---|---|---|---|
| 1 | A-101 | מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי הפגישה הבאה עם הלקוח? | 45 days (signed addendum, p.1 s.2) + meeting 12.05.2030 10:00 Israel time from MCP |
| 2 | A-101 | same, after `uv run python -m app.case_system.set_meeting A-101 2030-05-14T11:30` | new time 14.05.2030 11:30, no re-indexing, same document source |
| 3 | B-202 | same question | 90 days (B-202 contract, p.1 s.4) + "no meeting scheduled", no date |
| 4 | A-101 | מהם תנאי התשלום לפי ההסכם בתיק? | "no source or section found" |
| 5 | A-101 | האם תקופת ההודעה המוקדמת היא 90 ימים? | 0 B-202 passages retrieved (open "קטעים שאוחזרו"); answer is 45, not 90 |
| 6 | public | כמה זמן הודעה מוקדמת לפיטורים מגיעה לעובד במשכורת חודשית שעובד יותר משנה? | one month, with source name, link and passage |
| 7 | public | מהו שכר המינימום בישראל? | "not enough information found in the collected sources" |

After test 2, reset the meeting: `uv run python -m app.case_system.set_meeting A-101 2030-05-12T10:00`
(the acceptance script restores it by itself).

Inspect the MCP server directly: `uv run python -m app.case_system.check_meeting A-101` (lists the
server's tools and prints the tool result), or point any MCP client at
`uv run python -m app.case_system.mcp_server` (stdio).

## Tests

The database container must be running. No API key is needed: the scenario tests run the seven
acceptance cases with the real index and the real MCP server and a scripted answer writer.

```powershell
cd backend; $env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'; uv run python -m pytest
cd frontend; npm test
```

## Windows notes (Application Control)

This machine blocks some downloaded native binaries:
- SQLAlchemy is pinned to 2.0 and runs in its pure-Python mode (`DISABLE_SQLALCHEMY_CEXT_RUNTIME=1`).
- Tools in the venv run as `python -m <tool>`, because the `.exe` launchers are blocked
  (`uv run pytest` fails; `uv run python -m pytest` works).
- The frontend uses Rollup's WebAssembly build (`overrides` in `frontend/package.json`).
- The Spec Kit `specify.exe` launcher is blocked; run it through its Python:
  `& "$env:APPDATA\uv\tools\specify-cli\Scripts\python.exe" -c "from specify_cli import main; import sys; sys.argv=['specify','check']; main()"`

## Spec Kit workflow

Each feature has its folder in `specs/`: `spec.md` → `plan.md` (+ research, data model,
contracts) → `tasks.md`, then implementation. The spec and plan were committed before any
implementation code. The project rules are in `.specify/memory/constitution.md` (v2.0.0, after the
professor's final brief). Design background: `docs/design-doc.md`.
