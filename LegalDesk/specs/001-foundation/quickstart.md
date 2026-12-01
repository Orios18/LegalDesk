# Quickstart: Foundation (001)

How to run the system locally and check that the feature works. Contracts:
`contracts/api.md`, `contracts/access-matrix.md`. Data: `data-model.md`.

## Prerequisites

- Docker Desktop (for PostgreSQL)
- Python 3.12 and `uv`
- Node.js 20+ and npm

## Start

```powershell
Copy-Item .env.example .env            # demo values; change passwords if you like
docker compose up -d db                # PostgreSQL 17, creates roles and both databases
cd backend
$env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'   # see the Windows note in README.md
uv sync
uv run python -m alembic upgrade head      # runs as the owner role
uv run python -m app.seed                  # 3 fictional users; safe to run again
uv run python -m uvicorn app.main:app --reload   # http://127.0.0.1:8000
# second terminal
cd frontend
npm install
npm run dev                            # http://localhost:5173 (proxies /api)
```

`backend/scripts/dev.ps1` runs the first block up to the seed in one step.
Seed users: `partner`, `admin`, `lawyer`; passwords from `.env` (`SEED_PASSWORD_*`).

## Automated checks

```powershell
cd backend; $env:DISABLE_SQLALCHEMY_CEXT_RUNTIME='1'; uv run python -m pytest   # db container running
cd frontend; npm test
```

The backend suite must include:
- the permission suite: every action in this feature × {partner, admin, lawyer, signed-out,
  disabled} matches `contracts/access-matrix.md` (SC-003);
- audit coverage: each action in `data-model.md` writes exactly one entry (SC-004);
- fail-closed: audit writer forced to fail → the user change is not saved (SC-004, I5);
- append-only: `UPDATE`, `DELETE`, `TRUNCATE` on `audit_entries` fail when run directly as the
  app role (SC-005, I4).

## Manual validation (demo script)

| # | Steps | Expected |
|---|---|---|
| 1 | Open the app | Hebrew sign-in screen, right-to-left |
| 2 | Sign in as `lawyer` with a wrong password | generic error; same message as for an unknown user |
| 3 | Fail 5 more times within 15 min, then try the correct password | "try again later" (429) |
| 4 | Sign in as `admin`, create user `test.lawyer` (lawyer) | user appears in the list |
| 5 | As `admin`, try to make `test.lawyer` a managing partner | refused |
| 6 | Sign in as `test.lawyer` in another browser; as `admin`, disable them | `test.lawyer`'s next click goes to sign-in |
| 7 | As `admin`, open `/audit` | refused |
| 8 | Sign in as `partner`, open the audit view, filter by `admin` | steps 2–7 appear with correct actor, action and time |
| 9 | As `partner`, try to disable yourself | refused (not-self and last partner) |
| 10 | `docker compose exec db psql -U legaldesk_app -d legaldesk -c "delete from audit_entries"` | error from the append-only trigger/grant |
