# Implementation Plan: Foundation (Sign-in, Users and Roles, Access, Audit)

**Branch**: `001-foundation` | **Date**: 2026-12-01 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-foundation/spec.md`

## Summary

Build the skeleton every later feature stands on: a FastAPI backend, a Hebrew RTL React
frontend and PostgreSQL run locally with Docker Compose and Alembic. On top of it: username and
password sign-in with server-side sessions that can be revoked instantly; user management with
disable-never-delete and managing-partner protections; one `Access.can` decision point with the
full role matrix (including rows reserved for later features); and an append-only audit log
written in the same transaction as each sensitive action, protected in the database by a
trigger and by grants. Design choices are in [research.md](research.md).

## Technical Context

**Language/Version**: Python 3.12 (backend); TypeScript 5, strict mode (frontend)

**Primary Dependencies**: FastAPI, Pydantic v2, pydantic-settings, SQLAlchemy 2.0 (sync) with
psycopg 3, Alembic, argon2-cffi, Uvicorn; React 19, React Router, Vite

**Storage**: PostgreSQL 17 in Docker Compose; two DB roles (owner for migrations, app for runtime)

**Testing**: pytest + FastAPI TestClient against a real PostgreSQL test database; Vitest +
React Testing Library

**Target Platform**: local development machine (Windows 11 here; any OS with Docker); modern
desktop browsers

**Project Type**: web application (backend + frontend)

**Performance Goals**: every request in this feature under 500 ms locally; sign-in dominated by
Argon2 (~100–300 ms by design)

**Constraints**: fail closed (constitution II); no queues, caches or background jobs
(constitution VII); Hebrew RTL on every screen; no secrets in the repo

**Scale/Scope**: ~30 users; 6 screens (sign-in, home, user list, user form, change password,
audit view); ~12 API routes

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle / invariant | How this feature complies | Test |
|---|---|---|
| I. Invariants on the server | I4 and I5 enforced in the DB and the request transaction; nothing relies on the UI | append-only and fail-closed tests |
| I4 audit append-only | no write routes; trigger blocks UPDATE/DELETE/TRUNCATE; app role has only SELECT, INSERT (R5) | direct SQL as app role fails |
| I5 action + audit together | one transaction per request; audit insert before commit (R4) | failing audit writer → no change saved |
| I6–I8 (base) | matrix rows reserved: `conflict.decide` partner only; case and AI actions scoped `A` | matrix contract test |
| II. Fail closed | audit failure → 500 and rollback; unknown action/role → deny; disabled/expired session → 401; denial-audit failure still denies | tests per path |
| III. One decision point | `access.can` + target rules T1–T3 in the Access module only; `require(action)` dependency on every route | permission suite, every route × 5 caller types (SC-003) |
| IV. Audit | all FR-022 actions audited, incl. denials and failed sign-ins; no passwords in details | audit coverage test (SC-004) |
| V. Verified AI | not touched; `ai_summary.request` reserved in the matrix only | — |
| VI. Hebrew-first / RTL | `lang="he" dir="rtl"`, logical CSS properties, Hebrew strings module | manual RTL review (SC-008) |
| VII. Simplicity | modular monolith; sessions and rate limit in PostgreSQL, no Redis; sync SQLAlchemy | — |
| Tech constraints | FastAPI, React+TS, PostgreSQL, Alembic, Docker Compose; Argon2id; HttpOnly secure cookie; Origin check; `.env` only for secrets | — |

**Result (pre-research)**: PASS, no violations.
**Result (post-design)**: PASS. The design adds no components beyond the constitution's stack.
Rate limiting reads the audit log (R3) instead of adding storage.

## Project Structure

### Documentation (this feature)

```text
specs/001-foundation/
├── plan.md              # this file
├── research.md          # Phase 0
├── data-model.md        # Phase 1
├── quickstart.md        # Phase 1
├── contracts/
│   ├── api.md           # HTTP routes and error codes
│   └── access-matrix.md # role matrix and target rules
├── checklists/
│   └── requirements.md
└── tasks.md             # Phase 2 (/speckit-tasks, not created here)
```

### Source Code (LegalDesk/)

```text
docker-compose.yml          # PostgreSQL 17 only
.env.example                # DB URLs, frontend origin, seed passwords (demo)
db/init/                    # creates roles legaldesk_owner, legaldesk_app and both databases

backend/
├── pyproject.toml          # uv-managed
├── alembic.ini
├── migrations/             # Alembic env + versions (run as owner)
├── app/
│   ├── main.py             # app factory, routers, error handlers, Origin check
│   ├── config.py           # pydantic-settings
│   ├── db.py               # engine, per-request session/transaction dependency
│   ├── seed.py             # idempotent seed users
│   ├── errors.py           # error codes → HTTP
│   ├── modules/
│   │   ├── access/         # roles, actions, matrix, target rules, can/ensure, require()
│   │   ├── audit/          # AuditEntry model, record(), query for the audit view
│   │   ├── auth/           # sessions, password hashing, login/logout, rate limit, current_user
│   │   └── users/          # User model, user service (create/update/role/disable/enable/password)
│   └── api/
│       ├── auth.py         # /api/auth, /api/me
│       ├── users.py        # /api/users
│       ├── audit.py        # /api/audit
│       └── health.py
└── tests/
    ├── conftest.py         # test DB, transaction rollback, clients per role
    ├── unit/               # matrix, target rules, password policy
    ├── integration/        # routes, audit coverage, fail-closed, append-only, concurrency
    └── contract/           # permission suite generated from access-matrix

frontend/
├── index.html              # lang="he" dir="rtl"
├── vite.config.ts          # /api proxy
├── src/
│   ├── main.tsx, App.tsx   # router, auth guard
│   ├── api/                # fetch wrapper, typed calls
│   ├── auth/               # session context, RequireAuth, RequirePermission
│   ├── i18n/he.ts          # all UI strings
│   ├── pages/              # Login, Home, Users, UserForm, ChangePassword, Audit
│   └── styles/             # logical-property CSS
└── tests/
```

**Structure Decision**: web application with `backend/` and `frontend/` inside `LegalDesk/`.
Backend modules mirror design doc section 10 (Access, Audit, plus Auth and Users for this
feature); later features add `intake/`, `conflict/`, `cases/`, `documents/`, `ai_summary/`
next to them. API routers stay thin and contain no business rules.

## Complexity Tracking

No constitution violations; nothing to justify.
