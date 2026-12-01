# Contract: Role Matrix and Access Rules

The single source of permission decisions (constitution III). Implemented as a constant in the
Access module; this file is the contract that tests check against (SC-003).

`✓` = allowed for all targets · `A` = only on cases assigned to the user · blank = denied.
Anything not listed is denied. Signed-out and disabled users are denied everything except
`auth.login`.

## Actions enforced in this feature

| Action | Managing partner | Admin | Lawyer |
|---|---|---|---|
| `auth.login` / `auth.logout` / `me.read` | ✓ | ✓ | ✓ |
| `me.password_change` | ✓ | ✓ | ✓ |
| `user.list` / `user.read` | ✓ | ✓ | |
| `user.create` | ✓ | ✓ | |
| `user.update` | ✓ | ✓ | |
| `user.role_change` | ✓ | ✓ | |
| `user.disable` / `user.enable` | ✓ | ✓ | |
| `user.password_reset` | ✓ | ✓ | |
| `audit.read` | ✓ | | |

## Target rules (checked after the matrix, inside the Access module)

| Rule | Applies to | Effect |
|---|---|---|
| T1 not-self | `user.role_change`, `user.disable`, `user.password_reset` | denied when target = actor (FR-014; own password only via `/api/me/password`, FR-015) |
| T2 partner-only | any `user.*` write whose target is a managing partner, or whose new role is `managing_partner` | denied unless actor is a managing partner (FR-012) |
| T3 last-partner | `user.disable`, `user.role_change` away from `managing_partner` | denied if the target is the last active managing partner (FR-013) |

Every denial writes an `access.denied` audit entry with the action and the rule that failed.

## Actions reserved for later features (in the matrix now, enforced later)

| Action | Managing partner | Admin | Lawyer | Feature |
|---|---|---|---|---|
| `intake.create` | ✓ | ✓ | ✓ | 2 Intake |
| `person.read` | ✓ | ✓ | ✓ | 2 Intake |
| `conflict.run` | ✓ | ✓ | ✓ | 3 Conflict |
| `conflict.decide` | ✓ | | | 3 Conflict (I6) |
| `case.open` | ✓ | ✓ | | 4 Cases |
| `case.assign` | ✓ | ✓ | | 4 Cases |
| `case.read` / `case.search` | ✓ | ✓ | A | 4 Cases (I7) |
| `case.close` | ✓ | ✓ | | 4 Cases |
| `case.party_add` | ✓ | ✓ | A | 6 Re-check |
| `document.upload` / `document.read` | ✓ | ✓ | A | 5 Documents |
| `ai_summary.request` | ✓ | | A | 7 AI Summary (I8) |

Lawyers may run intake (design doc section 12) but cannot open cases; an admin or the partner
opens them. Later features may adjust these rows by amending this contract in their own plan.
