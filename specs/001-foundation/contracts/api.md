# Contract: HTTP API (Foundation)

Base path `/api`. JSON in and out. Authentication by session cookie `ld_session`
(see research R1). State-changing requests must carry an `Origin` header equal to the
configured frontend origin (R8). FastAPI also publishes the generated OpenAPI schema at
`/api/openapi.json`; this file is the human contract that it must match.

## Common errors

| Status | Body `code` | When |
|---|---|---|
| 400 | `invalid_current_password` | `POST /api/me/password` with a wrong current password |
| 401 | `not_authenticated` | no session, revoked, idle-expired, or user disabled |
| 403 | `forbidden` | Access denied (an `access.denied` entry is written) |
| 403 | `bad_origin` | missing or wrong `Origin` on a state-changing request |
| 404 | `not_found` | target does not exist (only after the actor passed `user.read`) |
| 409 | `stale_version` | optimistic-lock version mismatch (R7) |
| 409 | `username_taken` | username already used, ignoring case |
| 422 | `validation_error` | Pydantic validation failed; `details` lists fields |
| 429 | `rate_limited` | sign-in refused by the rate limit (R3) |
| 500 | `internal_error` | includes audit-write failure; the action was not applied |

Error body: `{ "code": str, "message": str (Hebrew), "details": object | null }`.

## Auth

| Method & path | Body | Success | Notes |
|---|---|---|---|
| `POST /api/auth/login` | `{username, password}` | 200 `Me`, sets cookie | generic 401 `invalid_credentials` for any failure (FR-004); 429 when rate-limited |
| `POST /api/auth/logout` | — | 204, clears cookie | revokes the session |
| `GET /api/me` | — | 200 `Me` | |
| `POST /api/me/password` | `{current_password, new_password}` | 204 | revokes the user's other sessions; wrong current password → 400 `invalid_current_password` (not an access denial, no `access.denied` entry) |

`Me` = `{id, full_name, username, role, permissions: string[]}`; `permissions` lists the
matrix actions the user holds, so the UI can hide controls (never the only protection).

## Users (admin, managing partner)

| Method & path | Body | Success |
|---|---|---|
| `GET /api/users?status=&role=` | — | 200 `User[]` sorted by full_name |
| `GET /api/users/{id}` | — | 200 `User` |
| `POST /api/users` | `{full_name, username, password, role}` | 201 `User` |
| `PATCH /api/users/{id}` | `{version, full_name?, username?}` | 200 `User` |
| `POST /api/users/{id}/role` | `{version, role}` | 200 `User` |
| `POST /api/users/{id}/disable` | `{version}` | 200 `User` |
| `POST /api/users/{id}/enable` | `{version}` | 200 `User` |
| `POST /api/users/{id}/password` | `{new_password}` | 204 (revokes the target's sessions) |

`User` = `{id, full_name, username, role, status, version, created_at, updated_at}`.
There is no `DELETE` route.

## Audit (managing partner)

| Method & path | Query | Success |
|---|---|---|
| `GET /api/audit` | `actor_id?, action?, from?, to?, page=1` | 200 `{items: AuditEntry[], page, page_size: 50, total}` newest first |

`AuditEntry` = `{id, occurred_at, actor: {id, full_name} | null, attempted_username, action,
outcome, target_type, target_id, details}`. There are no write routes.

## Health

`GET /api/health` → 200 `{status: "ok", db: "ok"}`; unauthenticated; no data.
