# Research: Foundation (001)

Decisions for the open technical questions in `plan.md`. Each one follows the constitution
(simplicity for one developer, fail closed, one access decision point, append-only audit).

## R1. Session mechanism

- **Decision**: server-side sessions. The browser holds an opaque random token (32 bytes) in a
  `Secure` (outside local dev), `HttpOnly`, `SameSite=Lax` cookie. The database stores only a
  SHA-256 hash of the token, with `user_id`, `created_at`, `last_seen_at`, `revoked_at`.
- **Rationale**: FR-007 and FR-008 need instant revocation (sign-out, disable) and an idle
  timeout. A session row is checked on every request anyway (FR-008 re-reads the user), so a
  lookup costs nothing extra at this scale. Hashing the token means a database leak does not
  leak live sessions.
- **Alternatives**: JWT in a cookie: cannot be revoked without a deny-list, which is a session
  table anyway. Starlette `SessionMiddleware` (signed cookie): same revocation problem.

## R2. Password hashing

- **Decision**: Argon2id via `argon2-cffi` with its default parameters; rehash on sign-in when
  parameters change (`check_needs_rehash`). Minimum length 12 (FR-003), no other composition
  rules.
- **Rationale**: current OWASP recommendation; the library is small and maintained.
- **Alternatives**: bcrypt: fine, but has a 72-byte input limit that matters for long Hebrew
  passphrases in UTF-8.

## R3. Sign-in rate limiting

- **Decision**: count `auth.login_failed` audit entries for the same (case-folded) attempted
  username in the last 15 minutes. At 5 or more, refuse without checking the password and write
  `auth.login_rate_limited`. Uses an index on `(action, attempted_username, occurred_at)`.
- **Rationale**: no new table, no in-memory state, survives restarts, and works across processes.
  The audit log already must hold failed sign-ins (FR-022), so it is the single source.
- **Alternatives**: in-memory counter (lost on restart, wrong with >1 worker); a separate
  `login_attempts` table (duplicates audit data); Redis (new component, against Principle VII).
- **Note**: limiting per username only lets an attacker lock out a known user for 15 minutes.
  Accepted for an internal tool with ~30 users; per-IP limiting can be added later.

## R4. Audit in the same transaction

- **Decision**: one SQLAlchemy `Session` (one DB transaction) per request, owned by a FastAPI
  dependency. Services receive that session and call `audit.record(db, ...)` before the request
  commits. Any exception, including from the audit insert, rolls back the whole transaction and
  returns an error (FR-024, I5, F3).
- **Refused permission checks**: the main transaction is rolled back, then the denial is written
  in a short separate transaction. If that separate write fails, the request is still denied
  (failing closed), and the failure is logged to the application log.
- **Failed sign-ins** are written in their own transaction (there is no action to roll back).
- **Testing fail-closed**: the audit writer is injected as a dependency, so tests override it
  with one that raises, and assert that the user change was not saved (SC-004).

## R5. Making the audit log append-only in the database

- **Decision**: two layers.
  1. A trigger on `audit_entries` that raises an exception on `UPDATE` and `DELETE`, plus a
     statement trigger that blocks `TRUNCATE`.
  2. Two database roles: the migration owner (`legaldesk_owner`) owns the tables; the
     application connects as `legaldesk_app`, granted only `SELECT, INSERT` on
     `audit_entries` (and normal DML on other tables).
- **Rationale**: the trigger blocks changes even through a direct SQL session as the app role
  (SC-005); the grant removes the privilege entirely. Only the owner could drop the trigger,
  and the owner is used only by migrations.
- **Alternatives**: grants only (owner can still edit); a hash chain over entries (detects but
  does not prevent; more work; a possible later hardening).

## R6. Access decision design

- **Decision**: `access.can(user, action, resource=None) -> Decision` in `app/modules/access`.
  The role matrix is a Python constant: `{Action: {Role: Scope}}` with `Scope` = `ALL` or
  `ASSIGNED_CASES`. Anything missing is denied. Disabled users and anonymous callers are
  denied before the matrix is read. Extra rules that depend on the target (cannot act on
  yourself, only a managing partner may touch a managing partner, last active managing
  partner) are written as named rule functions inside the Access module, so they stay in the
  one decision point.
- **Enforcement**: a FastAPI dependency `require(action)` calls `can` before the handler; for
  rules that need the target (e.g. the user being edited) the service calls `access.ensure`
  after loading the target. Both paths audit denials (R4).
- **`ASSIGNED_CASES`** is recorded in the matrix now but only enforced by feature 4 (Cases),
  which will add the assignment filter to case queries (constitution III).
- **Alternatives**: a policy library (Casbin, Oso): extra concept for ~20 rules; PostgreSQL RLS:
  later hardening option per the design doc.

## R7. Concurrent edits of the same user

- **Decision**: optimistic locking. `users.version` integer; edit requests send the version
  they read; `UPDATE … WHERE id = :id AND version = :v` and `version = version + 1`. Zero
  rows → `409 Conflict` "the user was changed by someone else, reload".
- **Last active managing partner (FR-013)**: when disabling or demoting a managing partner,
  lock all active managing-partner rows with `SELECT … FOR UPDATE`, count them, and refuse if
  the target is the last one. This prevents two partners demoting each other at the same time.

## R8. CSRF protection

- **Decision**: `SameSite=Lax` cookie plus a check on every state-changing request
  (`POST/PUT/PATCH/DELETE`) that the `Origin` header matches the configured frontend origin.
  Requests without a matching `Origin` are refused.
- **Rationale**: simple and sufficient for a same-site SPA; no token plumbing.
- **Alternatives**: double-submit CSRF token: more code for no gain at this scale.

## R9. Backend stack details

- **Decision**: Python 3.12, FastAPI, Pydantic v2 + `pydantic-settings`, SQLAlchemy 2.0
  (synchronous, `psycopg` 3 driver), Alembic, `argon2-cffi`, Uvicorn. Dependencies managed with
  `uv` (`pyproject.toml` + `uv.lock`). Lint/format with Ruff.
- **Rationale**: synchronous SQLAlchemy is easier to read and debug for one developer; at ~30
  users async gives nothing. Python 3.12 is installed on the dev machine.
- **Testing**: pytest + FastAPI `TestClient` against a real PostgreSQL test database (in the same
  Docker Compose service, separate database), never SQLite, because triggers, grants, row locks
  and case-insensitive unique indexes must be tested for real. Each test runs in a transaction
  that is rolled back, except tests of the separate-transaction audit paths, which truncate as
  the owner role.

## R10. Frontend stack details

- **Decision**: Vite + React 19 + TypeScript (strict), React Router, a small `fetch` wrapper
  (`credentials: "include"`), no global state library. `<html lang="he" dir="rtl">`, CSS logical
  properties (`margin-inline-start`, etc.) only, and a Hebrew-capable system font stack. All UI
  strings in one `he.ts` module. Vitest + React Testing Library for component tests.
- **Rationale**: smallest setup that meets FR-027; logical properties make RTL the default
  rather than an override.
- **Alternatives**: a component library (MUI with RTL plugin): large, and RTL needs extra
  setup; can be added later if forms grow.

## R11. Local running and migrations

- **Decision**: `docker compose` runs PostgreSQL 17 only; an init script creates the owner and
  app roles and the `legaldesk` and `legaldesk_test` databases. Backend and frontend run on the
  host (`uv run …`, `npm run dev`). Alembic migrations run as the owner role. The Vite dev
  server proxies `/api` to the backend, so the browser sees one origin.
- **Seed**: `uv run python -m app.seed` upserts three fictional users by username (idempotent,
  FR-029), with demo passwords documented in `quickstart.md` and read from `.env`.
- **Rationale**: matches design doc section 18 (Docker Compose with PostgreSQL; backend and
  frontend run locally) and keeps reloads fast.

## R12. Idle timeout and session cleanup

- **Decision**: on each request, if `now - last_seen_at > 8h` the session is revoked and the
  request is unauthenticated. `last_seen_at` is updated at most once per minute to avoid a write
  per request. Expired rows are left in place (no background jobs in the MVP); they are tiny.
