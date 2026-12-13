# LegalDesk

Internal case-management system for Meridian, a labor-law firm (~25 lawyers).
Course assignment: built with Spec-Driven Development (Spec Kit), extended later with MCP and/or RAG.

**Stack:** Python (FastAPI) · React + TypeScript · PostgreSQL · Hebrew UI (RTL)

## Core features
- **Client intake**: people and companies are stored once; client / opposing party is a role per case.
- **Conflict-of-interest check**: catches Hebrew name variants (כהן/כוהן, יצחק/איציק). It is a hard gate before a case opens, and a flagged result needs the managing partner's decision.
- **Cases and documents**: one place per case, access limited to assigned lawyers.
- **AI case summary**: every claim is checked against a verbatim quote from the case documents; unverified text is flagged. Behind a feature flag.
- **Audit log**: append-only, written in the same transaction as every sensitive action.

## Where things are
- `docs/design-doc.md`: the design file (Rami's guide). Start here.
- `.specify/`: Spec Kit templates, scripts and the project constitution (`.specify/memory/constitution.md`).
- `.claude/skills/`: Spec Kit slash commands for Claude Code (`/speckit-*`).
- `specs/`: created by `/speckit-specify`, one folder per feature.

## Status
| Stage | Status |
|---|---|
| Design steps 1–8 (problem → invariants) | ✅ Done |
| Checkpoint A: questions to Rami (Q1–Q4) | ⏭️ Skipped, replaced by working assumptions A6–A9 in the design doc |
| Design steps 9–16 (architecture → rollout) | ✅ Done (sections 10–18 of the design doc) |
| Spec Kit installed (`specify init`, Claude integration) | ✅ Done |
| Spec Kit: constitution | ✅ Done (v1.0.0) |
| Feature 001 Foundation (sign-in, users and roles, Access, Audit) | ✅ Implemented on branch `001-foundation` |
| Features 002–007 | ⬜ Next: 002 Intake |

## Run locally
Prerequisites: Docker Desktop, Python 3.12 with `uv`, Node.js 20+.

```powershell
powershell -File backend\scripts\dev.ps1     # .env, PostgreSQL, migrations, seed users
# terminal 1
cd backend; $env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'; uv run python -m uvicorn app.main:app --reload
# terminal 2
cd frontend; npm install; npm run dev        # open http://localhost:5173
```

Seed users (fictional, demo only): `partner` (managing partner), `admin`, `lawyer`.
Passwords are the `SEED_PASSWORD_*` values in `.env`.

Tests (the database container must be running):
```powershell
cd backend; $env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'; uv run python -m pytest
cd frontend; npm test
```

> Windows note (Application Control): this machine blocks some downloaded native binaries.
> - SQLAlchemy is pinned to 2.0 and runs in its pure-Python mode (`DISABLE_SQLALCHEMY_CEXT_RUNTIME=1`).
> - Tools in the venv run as `python -m <tool>`, because the `.exe` launchers are blocked.
> - The frontend uses Rollup's WebAssembly build (`overrides` in `frontend/package.json`).

Full validation guide: `specs/001-foundation/quickstart.md`.

## Build order (one Spec Kit feature each)
From design doc section 18:
1. Foundation: skeleton, DB + migrations, auth, users and roles, Access module, Audit module
2. Intake: Person, CaseParty, duplicate protection
3. Conflict check: Hebrew name matching, check state machine, partner decision (+ name test set)
4. Cases: open-case gate, lawyer assignments, search
5. Documents: upload and text extraction
6. Re-check on open cases and *on hold* status
7. AI summary with citation verifier (feature flag)

## Working with Spec Kit
Run Claude Code from this folder, then:
1. `/speckit-constitution`: once, from the design doc (stack, invariants I1–I12, fail-closed rules)
2. For each feature in the build order:
   `/speckit-specify` → `/speckit-clarify` (optional) → `/speckit-plan` → `/speckit-tasks` → `/speckit-analyze` (optional) → `/speckit-implement`

> Windows note: the `specify.exe` launcher is blocked by Application Control on this machine.
> Run the CLI through its Python instead:
> `& "$env:APPDATA\uv\tools\specify-cli\Scripts\python.exe" -c "from specify_cli import main; import sys; sys.argv=['specify','check']; main()"`

## Assumptions to revisit
If Rami answers differently, update `docs/design-doc.md` section 6 and re-run Spec Kit for the affected feature only:
- A6: solo submission is allowed
- A7: the extension is RAG and/or MCP; the core supports both
- A8: the requirements doc will not change the core
- A9: an external LLM API (Claude) may be used; the AI feature can be turned off

## Reference
- Guide: https://xperience.works/educational-content/building-a-design-file-from-scratch-with-an-ai-partner
- Spec Kit: https://github.com/github/spec-kit
