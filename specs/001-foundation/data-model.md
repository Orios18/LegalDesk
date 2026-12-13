# Data Model: Foundation (001)

PostgreSQL 17. All tables created by Alembic migrations run as `legaldesk_owner`; the
application connects as `legaldesk_app` (see research R5). Times are `timestamptz` in UTC.

## users

| Column | Type | Rules |
|---|---|---|
| id | bigint identity PK | |
| full_name | text | required, 2–100 chars, Hebrew allowed |
| username | text | required, 3–50 chars, `[A-Za-z0-9._-]` |
| password_hash | text | Argon2id string; never returned by the API |
| role | `user_role` enum | `managing_partner` \| `admin` \| `lawyer` |
| status | `user_status` enum | `active` \| `disabled`; default `active` |
| version | integer | starts at 1; +1 on every update (optimistic lock, R7) |
| created_at | timestamptz | default now() |
| updated_at | timestamptz | set on update |

- Unique index on `lower(username)` (FR-016).
- No delete: the app role has no `DELETE` grant on `users` (FR-011).
- Disabling revokes all of the user's open sessions in the same transaction (FR-007).

**State transitions**

```text
active ──disable──▶ disabled ──enable──▶ active
```

Guards (enforced by the Access module, see `contracts/access-matrix.md`):
- not on yourself (FR-014);
- target is `managing_partner` → actor must be `managing_partner` (FR-012);
- target is the last active `managing_partner` → refuse disable / demote (FR-013, R7).

## sessions

| Column | Type | Rules |
|---|---|---|
| id | bigint identity PK | |
| token_hash | bytea | SHA-256 of the cookie token; unique |
| user_id | bigint FK → users.id | |
| created_at | timestamptz | |
| last_seen_at | timestamptz | updated at most once per minute |
| revoked_at | timestamptz null | set on sign-out, disable, idle timeout |

A session is valid when `revoked_at is null`, `now - last_seen_at ≤ 8h`, and the user is
`active`. Validity is re-checked on every request (FR-008).

## audit_entries (append-only)

| Column | Type | Rules |
|---|---|---|
| id | bigint identity PK | |
| occurred_at | timestamptz | default now() |
| actor_user_id | bigint FK → users.id, null | the signed-in user who acted; null for `auth.login_failed` and `auth.login_rate_limited` (the caller is not authenticated; the account is in `target_*` and `attempted_username`) and for system actions (seed, `details.source = "seed"`) |
| attempted_username | text null | case-folded; set for `auth.*` entries |
| action | text | dotted name, e.g. `user.create` (list below) |
| outcome | text | `success` \| `denied` \| `failure` |
| target_type | text null | e.g. `user` |
| target_id | text null | id of the target |
| details | jsonb | before/after values, denial reason; never passwords or hashes |
| request_id | uuid | correlates entries of one request |

- Trigger `audit_entries_no_change`: `BEFORE UPDATE OR DELETE` raises an exception; a statement
  trigger blocks `TRUNCATE` (R5).
- Grants: `legaldesk_app` has only `SELECT, INSERT` (R5).
- Indexes: `(occurred_at desc)`; `(actor_user_id, occurred_at desc)`;
  `(action, attempted_username, occurred_at)` for rate limiting (R3).

**Action names in this feature**

| Action | When |
|---|---|
| `auth.login_success` | successful sign-in |
| `auth.login_failed` | wrong password, unknown or disabled user |
| `auth.login_rate_limited` | attempt refused by the rate limit |
| `auth.logout` | sign-out |
| `user.create` | user created |
| `user.update` | name or username changed (details: before/after) |
| `user.role_change` | role changed (details: from/to) |
| `user.disable` / `user.enable` | status changed |
| `user.password_change` | own password changed |
| `user.password_reset` | password set by admin / partner |
| `access.denied` | any refused permission check (details: action, reason) |

Viewing the audit log is not itself audited in this feature (read-only, partner only).

## Role matrix

Not a table: a versioned constant in the Access module (research R6). See
`contracts/access-matrix.md`.

## Seed data

Three demo users, upserted by username (idempotent), named after the team members (their
choice, 2026-12-13). A seed user that still has the earlier fictional seed name is renamed by the
next seed run (audited as `user.update`, source `seed`); a name changed in the app is kept.

| Username | Full name | Role |
|---|---|---|
| `partner` | אורי אזוביב | managing_partner |
| `admin` | עמית אמסלם | admin |
| `lawyer` | שי חדד | lawyer |

Passwords come from `.env` (`SEED_PASSWORD_*`), with demo defaults in `.env.example`.
