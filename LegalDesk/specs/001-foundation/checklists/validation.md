# Validation Record: Foundation (001)

**Date**: 2026-12-01 · **Branch**: `001-foundation`
**Against**: `quickstart.md` "Manual validation" and the spec's success criteria.

## Automated suites

| Suite | Result |
|---|---|
| Backend `pytest` (unit, integration, contract) | 151 passed |
| Frontend `vitest` | 6 passed |
| `ruff check` / `ruff format --check` | clean |
| `npm run build` (incl. `tsc -b`) | clean |

## Manual validation steps

"Automated" = proved by a named test. "Live" = checked against the running dev servers
(uvicorn + Vite proxy) with the seed users, by HTTP calls or in Chrome.

| # | Step | How verified | Result |
|---|---|---|---|
| 1 | Hebrew RTL sign-in screen | Live, Chrome screenshot | ✅ RTL, Hebrew labels |
| 2 | Wrong password = same generic error as unknown user | Automated: `test_auth.py::test_wrong_password_unknown_user_and_disabled_user_look_the_same` | ✅ |
| 3 | 6th attempt in 15 min refused (429) | Automated: `test_login_rate_limit.py` (5 tests) | ✅ |
| 4 | Admin creates a lawyer who can sign in | Automated: `test_users.py::test_admin_creates_lawyer_who_can_then_sign_in` | ✅ |
| 5 | Admin cannot grant managing partner | Automated: `test_users.py::test_admin_cannot_create_a_partner`, `test_target_rules.py` | ✅ |
| 6 | Disabled user's next request is refused | Automated (API 401): `test_users.py::test_disable_signs_the_user_out_on_their_next_request`. The UI redirect on any 401 is in `AuthContext`/`client.ts`; not clicked through by hand | ✅ API · UI redirect by code review only |
| 7 | Admin cannot open the audit view | Live: `GET /api/audit` as `admin` → 403; automated: `test_audit_view.py` | ✅ |
| 8 | Partner sees steps in the audit view with actor, action, time | Live, Chrome: audit table, Hebrew action names, denied rows highlighted | ✅ |
| 9 | Partner cannot disable themselves | Automated: `test_users.py::test_last_partner_cannot_disable_or_demote_themselves` | ✅ |
| 10 | `DELETE FROM audit_entries` as the app role fails | Automated: `test_audit_append_only.py` (app and owner roles; UPDATE, DELETE, TRUNCATE) | ✅ |

Live checks also confirmed: all three seed users sign in through the proxy with the right
role; `lawyer → GET /api/users` is 403; a POST without our `Origin` is 403.

## Success criteria

| SC | Status |
|---|---|
| SC-001 sign-in under 30 s | Not timed by hand; sign-in round trip is sub-second locally |
| SC-002 create a lawyer under 1 min | Not timed by hand; single form |
| SC-003 permission suite 100% | ✅ 60 route × caller cases in `test_route_permissions.py`; every route guarded (`test_every_route_guarded.py`) |
| SC-004 one entry per action; none without audit | ✅ `test_audit_coverage.py`, `test_audit_fail_closed.py` |
| SC-005 audit cannot be changed | ✅ `test_audit_append_only.py` |
| SC-006 disabled user refused next request | ✅ |
| SC-007 new developer running in 10 min | Not tried on a clean machine; README "Run locally" + `backend/scripts/dev.ps1` |
| SC-008 RTL review | ✅ Login, users, audit screens reviewed in Chrome; CSS uses logical properties only. Home, user form and change-password screens not screenshotted |

## Open items

- Spot-check the home, user-form and change-password screens in the browser (SC-008).
- Time SC-001/SC-002 during the demo rehearsal.
- Try the README from a clean checkout on another machine (SC-007).
