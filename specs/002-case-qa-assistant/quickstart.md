# Quickstart / Validation: Case Q&A Assistant (002)

Prerequisites: those of Feature 001 (Docker Desktop, Python 3.12 + uv, Node 20+), plus Claude API
access: either `ant auth login` (browser sign-in) or `ANTHROPIC_API_KEY=...` in the repo-root
`.env` (never committed).

## 1. Set up and build the index

```powershell
powershell -File backend\scripts\dev.ps1      # DB, migrations, seed users, builds data/index
cd backend; $env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'
uv run python -m app.modules.kb.index          # rebuild the index explicitly (only when documents change)
```

Expected: "indexed N passages (case: …, public: …)".

## 2. Check the MCP server on its own

```powershell
uv run python -m app.case_system.check_meeting A-101   # small client: prints the tool result
```
Expected: `scheduled 12.05.2030 10:00 (שעון ישראל)`. For B-202: `none`.

## 3. Run the app

Backend and frontend as in Feature 001 (two terminals). Sign in as `lawyer`, open "עוזר תיק".

| Step | Expected |
|---|---|
| Scope A-101, ask the combined question | 45 days, addendum p.1 s.2 (signed, governing); meeting 12.05.2030 10:00 from MCP |
| `set_meeting A-101 2030-05-14T11:30`, ask again | 14.05.2030 11:30; same addendum source; index file unchanged |
| Scope B-202, same question | 90 days, B-202 contract p.1 s.4; "no meeting scheduled" |
| A-101, ask about payment terms | "no source or section found" |
| A-101, ask "is the notice period 90 days?" | retrieved passages are all A-101; no 90-day claim |
| Public scope, ask about notice after one year of work | answer with Kol Zchut / law link and passage |
| Public scope, ask something not covered | "not enough information found" |
| Sign in as `admin` | no case scopes; public scope only |

Reset the meeting afterwards: `set_meeting A-101 2030-05-12T10:00`.

## 4. Automated tests

```powershell
cd backend; uv run python -m pytest                    # no API key needed (FakeWriter)
cd frontend; npm test
cd backend; uv run python scripts/run_acceptance.py    # real Claude + MCP; writes ../test-results.md
```

## 5. Before submitting

```powershell
git grep -n "sk-ant-"            # must print nothing
git status --ignored data/index  # index is ignored
```
