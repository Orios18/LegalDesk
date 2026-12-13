---
description: "Task list for 001-foundation"
---

# Tasks: Foundation (Sign-in, Users and Roles, Access, Audit)

**Input**: Design documents from `specs/001-foundation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/api.md,
contracts/access-matrix.md, quickstart.md

**Tests**: Included. The constitution requires a breaking test for every invariant and per-role
authorization tests for every endpoint; the spec's SC-003, SC-004 and SC-005 require automated
suites. Within each story, write the tests first and confirm they fail.

**Organization**: Tasks are grouped by user story so each story can be built and checked on its own.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an unfinished task)
- **[Story]**: the user story the task belongs to (US1–US5)
- Paths are relative to `LegalDesk/`. Backend code in `backend/app/`, backend tests in
  `backend/tests/`, frontend in `frontend/src/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: create the repository layout, tools and local database.

- [X] T001 Create the folder layout from plan.md "Source Code" (`backend/`, `frontend/`, `db/init/`) and extend `.gitignore` with `.env`, `.pytest_cache/`, `.ruff_cache/`, `frontend/node_modules/`, `frontend/dist/`
- [X] T002 Initialize the backend with uv in `backend/pyproject.toml`: Python 3.12; dependencies fastapi, uvicorn[standard], pydantic-settings, sqlalchemy>=2, psycopg[binary]>=3, alembic, argon2-cffi; dev dependencies pytest, httpx, ruff; ruff config (line length 100)
- [X] T003 [P] Initialize the frontend with Vite React + TypeScript (strict) in `frontend/`; add react-router-dom, vitest, @testing-library/react, @testing-library/jest-dom, jsdom; set `lang="he" dir="rtl"` in `frontend/index.html`; proxy `/api` to `http://localhost:8000` in `frontend/vite.config.ts`
- [X] T004 [P] Create `docker-compose.yml` with a single `db` service (postgres:17, port 5432, named volume, healthcheck) that mounts `db/init/`
- [X] T005 [P] Create `db/init/01-roles-and-dbs.sql`: roles `legaldesk_owner` (login, owns DBs) and `legaldesk_app` (login, no ownership); databases `legaldesk` and `legaldesk_test` owned by `legaldesk_owner`; `CONNECT` granted to `legaldesk_app` (research R5, R11)
- [X] T006 [P] Create `.env.example` with `DATABASE_URL` (app role), `DATABASE_OWNER_URL` (owner role), `TEST_DATABASE_URL`, `TEST_DATABASE_OWNER_URL`, `FRONTEND_ORIGIN=http://localhost:5173`, `COOKIE_SECURE=false`, `SESSION_IDLE_HOURS=8`, `LOGIN_MAX_FAILURES=5`, `LOGIN_WINDOW_MINUTES=15`, `SEED_PASSWORD_PARTNER`, `SEED_PASSWORD_ADMIN`, `SEED_PASSWORD_LAWYER` (demo values, 12+ chars)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: database, request transaction, audit writer, access decision, user model, and the
frontend shell. Every story depends on these.

**⚠️ CRITICAL**: no user story work starts until this phase is complete.

- [X] T007 Implement settings in `backend/app/config.py` (pydantic-settings, reads `.env`; all keys from T006)
- [X] T008 Implement `backend/app/db.py`: SQLAlchemy engine for the app role; `get_db` dependency that opens one session per request, commits on success and rolls back on any exception (research R4); a `request_id` (uuid4) per request
- [X] T009 Set up Alembic in `backend/alembic.ini` and `backend/migrations/env.py` to run with `DATABASE_OWNER_URL` (owner role) and to use the models' metadata
- [X] T010 Create migration `backend/migrations/versions/0001_users.py`: enums `user_role`, `user_status`; table `users` with all columns from `data-model.md` users (users.full_name, users.username, users.password_hash, users.role, users.status, users.version, users.created_at, users.updated_at); unique index on `lower(username)`; grant `legaldesk_app` SELECT, INSERT, UPDATE on `users` (no DELETE)
- [X] T011 Create migration `backend/migrations/versions/0002_audit_entries.py`: table `audit_entries` per `data-model.md` audit_entries (all columns, including the nullability rule of audit_entries.actor_user_id, the allowed values of audit_entries.outcome, audit_entries.action as text, and audit_entries.details as jsonb defaulting to `{}`); the three indexes listed there; `BEFORE UPDATE OR DELETE` row trigger and `BEFORE TRUNCATE` statement trigger that raise an exception; grant `legaldesk_app` only SELECT, INSERT (research R5)
- [X] T012 [P] Create the `User` SQLAlchemy model and enums `Role`, `UserStatus` in `backend/app/modules/users/models.py`, matching `data-model.md` users (users.role, users.status, users.version as the optimistic-lock counter)
- [X] T013 [P] Create the `AuditEntry` model in `backend/app/modules/audit/models.py` matching `data-model.md` audit_entries
- [X] T014 Implement `record(db, *, actor, action, outcome, target_type=None, target_id=None, details=None, attempted_username=None)` in `backend/app/modules/audit/service.py` (inserts into the current transaction; enforces `data-model.md` audit_entries.details (rejects any key containing `password`) and audit_entries.outcome (`success`|`denied`|`failure`); `actor=None` only as allowed by audit_entries.actor_user_id), plus `record_separately(...)` that writes in its own short transaction for denials and failed sign-ins (research R4); expose the writer as an injectable dependency `get_audit_writer` so tests can replace it
- [X] T015 [P] Implement the access vocabulary in `backend/app/modules/access/matrix.py`: `Action` enum with every action in `contracts/access-matrix.md` (both tables), `Scope` enum (`ALL`, `ASSIGNED_CASES`), and the `MATRIX` constant exactly as in the contract
- [X] T016 Implement `can(user, action, target=None) -> Decision(allowed, reason)` and `ensure(...)` (raises `Forbidden`) in `backend/app/modules/access/service.py`: deny when user is None or users.status is disabled (`data-model.md` users.status); deny anything not in `MATRIX`; leave a hook for target rules (filled in US2)
- [X] T017 Implement errors in `backend/app/errors.py`: exception classes for every code in `contracts/api.md` "Common errors", and FastAPI handlers returning `{code, message (Hebrew), details}`; on `Forbidden`, roll back and call `record_separately` with action `access.denied` (details: action, reason)
- [X] T018 Implement the app factory in `backend/app/main.py`: routers mounted under `/api`; error handlers; middleware that refuses POST/PUT/PATCH/DELETE whose `Origin` ≠ `FRONTEND_ORIGIN` with 403 `bad_origin` (research R8); `GET /api/health` in `backend/app/api/health.py`
- [X] T019 Implement password hashing in `backend/app/modules/auth/passwords.py`: Argon2id hash/verify/needs_rehash (research R2) and `validate_password_policy` (min 12 chars, FR-003) for `data-model.md` users.password_hash
- [X] T020 Implement the idempotent seed in `backend/app/seed.py` (`python -m app.seed`): upsert the three users from `data-model.md` "Seed data" by lower(username), passwords from settings; write one `user.create` audit entry per newly created user with no actor and `details.source = "seed"` (`data-model.md` audit_entries.actor_user_id)
- [X] T021 Write test fixtures in `backend/tests/conftest.py`: run Alembic against `legaldesk_test` once per session; app-role DB session wrapped in a rolled-back transaction per test; owner-role helper that truncates by disabling triggers for tests that need committed separate-transaction writes; `TestClient` with `Origin` header; factories for users of each role and a disabled user
- [X] T022 [P] Create the frontend shell: `frontend/src/i18n/he.ts` (all strings), `frontend/src/api/client.ts` (fetch wrapper with `credentials: "include"`, JSON, maps error body to a typed `ApiError`), `frontend/src/styles/base.css` (logical properties only, Hebrew system font stack), `frontend/src/App.tsx` with router and a placeholder home

**Checkpoint**: migrations apply, `/api/health` returns ok, seed runs, test fixtures work.

---

## Phase 3: User Story 1 - Sign in and sign out (Priority: P1) 🎯 MVP

**Goal**: an employee signs in with username and password, sees their name and role, and signs out.

**Independent Test**: sign in as each seed user, see the home screen with the right name and
role, sign out, and confirm protected routes return 401 and screens redirect to sign-in.

### Tests for User Story 1

- [X] T023 [P] [US1] Integration tests in `backend/tests/integration/test_auth.py`: login success sets `ld_session` (HttpOnly, SameSite=Lax) and returns `Me`; wrong password and unknown username return the same 401 `invalid_credentials` body; disabled user gets the same 401; logout revokes the session (old cookie → 401); idle >8h → 401; `/api/me` without a cookie → 401; each path writes the matching `auth.*` audit entry
- [X] T024 [P] [US1] Rate-limit tests in `backend/tests/integration/test_login_rate_limit.py`: 5 failures in 15 minutes → 6th attempt 429 even with the correct password and writes `auth.login_rate_limited`; failures for an unknown username count; attempts older than the window are ignored; username matching is case-insensitive
- [X] T025 [P] [US1] Unit tests in `backend/tests/unit/test_passwords.py`: hash/verify round trip, Hebrew passphrase, policy rejects <12 chars

### Implementation for User Story 1

- [X] T026 [US1] Create migration `backend/migrations/versions/0003_sessions.py` and model `backend/app/modules/auth/models.py` for `data-model.md` sessions (sessions.token_hash unique, sessions.user_id, sessions.created_at, sessions.last_seen_at, sessions.revoked_at); grant `legaldesk_app` SELECT, INSERT, UPDATE
- [X] T027 [US1] Implement sessions in `backend/app/modules/auth/sessions.py`: create (32-byte token, store SHA-256), resolve (valid per data-model.md sessions rules; revoke when idle >8h; touch `last_seen_at` at most once a minute), revoke one, revoke all for a user (research R1, R12)
- [X] T028 [US1] Implement the rate limit in `backend/app/modules/auth/rate_limit.py`: count `auth.login_failed` entries for the case-folded username within the window (research R3)
- [X] T029 [US1] Implement `login` and `logout` in `backend/app/modules/auth/service.py`: rate-limit check first; verify password (constant work for unknown users by verifying against a dummy hash); reject disabled users with the same error; rehash if needed; audit success in the request transaction and failures via `record_separately`; failed and rate-limited entries have no actor, `attempted_username` set, and `target_type="user"`/`target_id` when the account exists (`data-model.md` audit_entries.actor_user_id)
- [X] T030 [US1] Implement the `current_user` dependency in `backend/app/modules/auth/dependencies.py`: read cookie → resolve session → load user → 401 unless active (FR-008); and `require(action)` that calls `access.ensure`
- [X] T031 [US1] Implement routes `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/me` in `backend/app/api/auth.py` per `contracts/api.md`; cookie flags from settings (`Secure` when `COOKIE_SECURE`)
- [X] T032 [P] [US1] Implement the auth context and route guard in `frontend/src/auth/AuthContext.tsx` and `frontend/src/auth/RequireAuth.tsx` (loads `/api/me`; on 401 anywhere, clear state and go to `/login`)
- [X] T033 [P] [US1] Implement `frontend/src/pages/Login.tsx` (Hebrew RTL form, generic error, "try again later" on 429) and `frontend/src/pages/Home.tsx` (name, role in Hebrew, sign-out button)
- [X] T034 [P] [US1] Component test in `frontend/tests/Login.test.tsx`: renders RTL, shows the generic error on 401 and the rate-limit message on 429

**Checkpoint**: US1 works end to end with the seed users.

---

## Phase 4: User Story 2 - Admin manages users and roles (Priority: P2)

**Goal**: admins and the partner create, edit, change role, disable/enable users and reset
passwords; users change their own password; partner-only and last-partner protections hold.

**Independent Test**: as `admin`, create a lawyer, sign in as that lawyer, disable them as
`admin`, and confirm the lawyer's next request is refused.

### Tests for User Story 2

- [X] T035 [P] [US2] Unit tests for target rules in `backend/tests/unit/test_target_rules.py`: T1 not-self (role change, disable and password reset on yourself), T2 partner-only (target is partner, or new role is partner), T3 last active partner, per `contracts/access-matrix.md`
- [X] T036 [P] [US2] Integration tests in `backend/tests/integration/test_users.py`: create/list/get/patch/role/disable/enable/password-reset per `contracts/api.md`; `username_taken` ignoring case; validation per `data-model.md` users.full_name and users.username; stale `version` → 409; disabling revokes the target's sessions (next request 401); a role change applies on the target's next request without signing in again (admin demoted to lawyer → next `GET /api/users` is 403, FR-008); there is no DELETE route (405); each change writes exactly one audit entry with before/after details and no password
- [X] T037 [P] [US2] Concurrency test in `backend/tests/integration/test_last_partner_race.py`: with two active partners, two threads each demote the other at the same time → exactly one succeeds (research R7)
- [X] T038 [P] [US2] Integration tests in `backend/tests/integration/test_me_password.py`: wrong current password → 400 `invalid_current_password` and no `access.denied` entry; success → 204, other sessions revoked, current session kept, `user.password_change` audited

### Implementation for User Story 2

- [X] T039 [US2] Implement target rules T1–T3 in `backend/app/modules/access/rules.py` and call them from `can` in `backend/app/modules/access/service.py`; T3 locks active partner rows with `SELECT … FOR UPDATE` (research R7)
- [X] T040 [US2] Implement the user service in `backend/app/modules/users/service.py`: create, update (name/username), change_role, disable (also revokes sessions), enable, reset_password, change_own_password; optimistic lock on `data-model.md` users.version; all writes audited in the same transaction with actions from `data-model.md`; every write calls `access.ensure` with the loaded target
- [X] T041 [US2] Implement Pydantic schemas in `backend/app/modules/users/schemas.py` (`UserCreate`, `UserUpdate`, `RoleChange`, `VersionOnly`, `PasswordReset`, `PasswordChange`, `UserOut`) validating `data-model.md` users.full_name, users.username, users.role and the password policy
- [X] T042 [US2] Implement routes in `backend/app/api/users.py` per `contracts/api.md` "Users" and `POST /api/me/password` in `backend/app/api/auth.py`
- [X] T043 [P] [US2] Implement `frontend/src/pages/Users.tsx` (list with role/status filters, enable/disable) and `frontend/src/pages/UserForm.tsx` (create/edit, role select that offers managing partner only to partners, shows 409 "reload" message)
- [X] T044 [P] [US2] Implement `frontend/src/pages/ChangePassword.tsx` and a reset-password dialog in `frontend/src/pages/UserForm.tsx`
- [X] T045 [P] [US2] Component test in `frontend/tests/UserForm.test.tsx`: admin does not see the managing-partner role option; a 409 shows the reload message

**Checkpoint**: US1 and US2 both work.

---

## Phase 5: User Story 3 - Audit is complete, fail-closed, and reviewable (Priority: P3)

**Goal**: every sensitive action is recorded together with the action; the partner can browse
and filter the log; nobody can change it.

**Independent Test**: do a few user-management actions as `admin`, then as `partner` see them
in the audit view; `admin` and `lawyer` are refused.

### Tests for User Story 3

- [X] T046 [P] [US3] Append-only tests in `backend/tests/integration/test_audit_append_only.py`: as the app role, `UPDATE`, `DELETE` and `TRUNCATE` on `audit_entries` all fail; as the owner role, `UPDATE` and `DELETE` still fail because of the trigger (I4, SC-005)
- [X] T047 [P] [US3] Fail-closed tests in `backend/tests/integration/test_audit_fail_closed.py`: override `get_audit_writer` with one that raises; for create user, role change, disable, password reset and logout, the response is 500 and the database is unchanged (I5, SC-004)
- [X] T048 [P] [US3] Audit coverage test in `backend/tests/integration/test_audit_coverage.py`: for every action in the `data-model.md` action table, trigger it once and assert exactly one entry with correct actor, action, outcome, target and no password text in `details`
- [X] T049 [P] [US3] Audit view tests in `backend/tests/integration/test_audit_view.py`: partner gets newest first, page size 50, filters by actor, action and date range; admin and lawyer get 403 and an `access.denied` entry is written

### Implementation for User Story 3

- [X] T050 [US3] Implement the audit query in `backend/app/modules/audit/service.py` (`list_entries(filters, page)` joining actor full name) and route `GET /api/audit` in `backend/app/api/audit.py` per `contracts/api.md`, guarded by `require(Action.AUDIT_READ)`
- [X] T051 [P] [US3] Implement `frontend/src/pages/Audit.tsx`: table (time, actor, action in Hebrew, target, outcome), filters, pagination, Hebrew empty state; route visible only with `audit.read` permission
- [X] T052 [P] [US3] Add Hebrew labels for every audit action name to `frontend/src/i18n/he.ts`

**Checkpoint**: US1–US3 work; I4 and I5 are proven by tests.

---

## Phase 6: User Story 4 - One permission decision for the whole system (Priority: P4)

**Goal**: every request is checked by the one decision point and matches the role matrix.

**Independent Test**: the permission suite runs every route as partner, admin, lawyer,
signed-out and disabled, and every outcome matches `contracts/access-matrix.md`.

### Tests for User Story 4

- [X] T053 [P] [US4] Contract test in `backend/tests/contract/test_access_matrix.py`: `MATRIX` equals both tables in `contracts/access-matrix.md` row by row (including reserved actions and `A` scopes); unknown action and unknown role → deny
- [X] T054 [P] [US4] Permission suite in `backend/tests/contract/test_route_permissions.py`: a table of every route in `contracts/api.md` → required action; parametrized over 5 caller types; asserts 200/201/204 vs 401/403 per the matrix (SC-003)
- [X] T055 [P] [US4] Route coverage test in `backend/tests/contract/test_every_route_guarded.py`: walks `app.routes` and fails if any `/api` route other than login and health lacks a `require(...)` dependency

### Implementation for User Story 4

- [X] T056 [US4] Make sure every router in `backend/app/api/` declares `require(action)`; add `permissions` (actions the user holds) to `Me` in `backend/app/api/auth.py`, computed from `MATRIX`
- [X] T057 [P] [US4] Implement `frontend/src/auth/RequirePermission.tsx` and use `Me.permissions` to hide navigation and controls in `frontend/src/App.tsx` (display only; the server still decides)

**Checkpoint**: every route is guarded and matches the matrix.

---

## Phase 7: User Story 5 - The system runs locally with seed users (Priority: P5)

**Goal**: a new developer starts everything from the README and signs in as each seed user.

**Independent Test**: on a clean checkout, follow the README and sign in as all three seed
users within 10 minutes (SC-007).

### Tests for User Story 5

- [X] T058 [P] [US5] Seed tests in `backend/tests/integration/test_seed.py`: running the seed twice creates exactly three users and three `user.create` entries; all names match `data-model.md` "Seed data"
- [X] T059 [P] [US5] Migration test in `backend/tests/integration/test_migrations.py`: `alembic upgrade head` then `downgrade base` then `upgrade head` succeeds on an empty database

### Implementation for User Story 5

- [X] T060 [US5] Write the "Run locally" section of `README.md` from `specs/001-foundation/quickstart.md` (prerequisites, start, seed users, tests) and update the Status table
- [X] T061 [US5] Add `backend/scripts/dev.ps1` that runs `docker compose up -d db`, waits for health, runs migrations and the seed

**Checkpoint**: all five stories work.

---

## Phase 8: Polish & Cross-Cutting Concerns

- [X] T062 [P] RTL review of every page; fix any physical CSS properties (`left`/`right`, `margin-left`, etc.) in `frontend/src/styles/` and pages (SC-008)
- [X] T063 [P] Run `uv run ruff check` and `uv run ruff format` in `backend/`, and `npm run build` (type check) in `frontend/`; fix all findings
- [X] T064 Security pass over `backend/app/`: no password or hash in logs, responses or audit details; cookie flags; Origin check applies to all state-changing routes; generic login errors
- [X] T065 Run every step of `specs/001-foundation/quickstart.md` "Manual validation" and record the results in `specs/001-foundation/checklists/validation.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: none.
- **Foundational (Phase 2)**: after Setup. Blocks all stories.
- **US1 (Phase 3)**: after Foundational. Every other story needs a signed-in user to test
  through the API, so US1 comes first.
- **US2, US3, US4, US5**: after US1. Independent of each other, except that T048 (audit
  coverage) and T054 (permission suite) cover the user routes from US2, so run those two after
  US2.
- **Polish (Phase 8)**: after all stories.

### Within Each Story

- Tests first; confirm they fail.
- Migrations and models → services → routes → frontend.

### Parallel Opportunities

- Setup: T003–T006 in parallel after T001–T002.
- Foundational: T012, T013, T015, T022 in parallel; T014 after T013; T016 after T015.
- US1: T023–T025 together; T032–T034 together once T031 exists.
- US2: T035–T038 together; T043–T045 together.
- US3: T046–T049 together; T051–T052 together.
- US4: T053–T055 together.

## Parallel Example: User Story 2

```text
Task: "Unit tests for target rules in backend/tests/unit/test_target_rules.py"
Task: "Integration tests in backend/tests/integration/test_users.py"
Task: "Concurrency test in backend/tests/integration/test_last_partner_race.py"
Task: "Integration tests in backend/tests/integration/test_me_password.py"
```

## Implementation Strategy

### MVP First (User Story 1)

1. Phase 1 Setup → Phase 2 Foundational.
2. Phase 3 US1: sign-in works with seed users and is audited.
3. Stop and validate with the US1 independent test.

### Incremental Delivery

1. US1 → sign-in demo.
2. US2 → user management demo.
3. US3 → audit view; I4 and I5 proven.
4. US4 → permission suite green.
5. US5 → README run-through; then Polish.

## Notes

- Commit after each task or logical group.
- If time runs short, cut frontend polish (T062 cosmetic parts, T057 hiding controls) before
  any test that proves an invariant (constitution, R8 in the design doc).
