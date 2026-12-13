# Feature Specification: Foundation (Sign-in, Users and Roles, Access, Audit)

**Feature Branch**: `001-foundation`

**Created**: 2026-12-01

**Status**: Draft

**Input**: User description: "Foundation (build-order step 1 from docs/design-doc.md section 18): project skeleton (FastAPI backend, React+TypeScript RTL Hebrew frontend, PostgreSQL via Docker Compose, Alembic migrations), authentication (login/logout, hashed passwords, rate-limited login, secure HTTP-only session cookie), users and roles (managing partner, admin, lawyer; W7 user management: create, edit, disable, change role; users never deleted; only managing partner grants managing-partner role; disabled users lose access on next request), the Access module (single Access.can(user, action, resource) decision point, role matrix from design doc section 12), and the Audit module (append-only, written in the same DB transaction as each sensitive action, fail-closed; partner-only audit view; logins and user/role changes audited). Invariants: I4, I5, plus the base for I6–I8. Seed: one fictional user per role."

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Sign in and sign out (Priority: P1)

A Meridian employee (managing partner, admin or lawyer) opens LegalDesk, sees a Hebrew,
right-to-left sign-in screen, enters their username and password, and reaches a home screen
that shows their name and role. They can sign out at any time. Everything else in LegalDesk
depends on knowing who the user is.

**Why this priority**: no other feature can enforce permissions or record who did what
without a signed-in user.

**Independent Test**: with the three seeded users, sign in as each one, see the home screen
with the correct name and role, sign out, and confirm protected screens are no longer
reachable.

**Acceptance Scenarios**:

1. **Given** an active user with a correct password, **When** they sign in, **Then** they
   reach the home screen showing their name and role, in Hebrew and right-to-left.
2. **Given** a wrong password or an unknown username, **When** someone tries to sign in,
   **Then** they see the same generic error message in both cases and are not signed in.
3. **Given** a signed-in user, **When** they sign out, **Then** any further request with
   their old session is treated as not signed in.
4. **Given** 5 failed sign-in attempts for one username within 15 minutes, **When** a sixth
   attempt is made in that window, **Then** it is refused without checking the password,
   with a message to try again later.
5. **Given** a user who is not signed in, **When** they open any screen other than sign-in,
   **Then** they are sent to the sign-in screen.

---

### User Story 2 - Admin manages users and roles (Priority: P2)

An admin creates accounts for new lawyers and admins, edits their name and username,
changes their role, and disables people who leave. Users are never deleted. Only the
managing partner can make someone a managing partner or change a managing partner's
account.

**Why this priority**: the firm needs real accounts for its ~25 lawyers before any case work;
the role a user holds drives every later permission.

**Independent Test**: as the seeded admin, create a lawyer, sign in as that lawyer, then
disable them as admin and confirm the lawyer's next request is refused.

**Acceptance Scenarios**:

1. **Given** a signed-in admin, **When** they create a user with full name, unique
   username, initial password and role *lawyer* or *admin*, **Then** the user can sign in.
2. **Given** a signed-in admin, **When** they try to give anyone the *managing partner*
   role, or to edit, disable or change the role of a managing partner, **Then** the action
   is refused.
3. **Given** a signed-in managing partner, **When** they give another user the *managing
   partner* role, **Then** the change takes effect.
4. **Given** a user who is currently signed in, **When** an admin disables them, **Then**
   their very next request is refused and they are signed out.
5. **Given** a disabled user, **When** an admin or the managing partner re-enables them,
   **Then** they can sign in again.
6. **Given** a signed-in lawyer, **When** they try to view or change user accounts, **Then**
   the action is refused.
7. **Given** any user list, **When** anyone looks for a delete option, **Then** none exists;
   only disable.

---

### User Story 3 - Every sensitive action is recorded, and the partner can review it (Priority: P3)

Every sensitive action (sign-in success and failure, sign-out, user creation, user edits,
role changes, disable and re-enable, password changes, refused access attempts) is recorded
with who did it, what, to what, and when. The record and the action are all-or-nothing: if
the record cannot be written, the action does not happen. The managing partner can browse
and filter the audit log; no one can change or delete entries.

**Why this priority**: G5 (know who did what and when) and invariants I4 and I5 must be in
place before the first sensitive business action (intake, conflict decisions) exists.

**Independent Test**: perform a few user-management actions as the admin, then as the
managing partner open the audit view and see each action with the correct actor, target and
time; confirm the admin and lawyer cannot open the audit view.

**Acceptance Scenarios**:

1. **Given** any sensitive action listed above, **When** it succeeds, **Then** exactly one
   matching audit entry exists with actor, action, target, time and outcome.
2. **Given** the audit log cannot be written (simulated failure), **When** a user attempts a
   sensitive action, **Then** the action is not applied and the user sees an error.
3. **Given** a signed-in managing partner, **When** they open the audit view, **Then** they
   see entries newest first and can filter by user, action type and date range.
4. **Given** a signed-in admin or lawyer, **When** they try to open the audit view, **Then**
   access is refused (and the refusal itself is recorded).
5. **Given** any user, including the managing partner, **When** they try to edit or delete an
   audit entry by any means the system offers, **Then** no such operation exists, and the
   stored data rejects changes even when attempted below the application.

---

### User Story 4 - One permission decision for the whole system (Priority: P4)

Every request is checked against one central permission decision, based on the user's role
and status, before anything is read or changed. The role matrix covers user management and
the audit view now, and has entries reserved for later features (intake, cases, conflict
decisions, documents, AI summary), so later features add rules instead of inventing their own.

**Why this priority**: it is the base for I6–I8 in later features. Users experience it only
indirectly, through correct refusals.

**Independent Test**: an automated suite that calls every action available in this feature
as each role (and as a signed-out visitor and a disabled user) and checks allow/deny against
the role matrix.

**Acceptance Scenarios**:

1. **Given** the role matrix, **When** each role attempts each action in this feature,
   **Then** the outcome matches the matrix in every case.
2. **Given** an action or role that the matrix does not list, **When** permission is asked,
   **Then** the answer is deny.
3. **Given** a user hides or alters screen elements in their browser, **When** they send a
   request the matrix denies, **Then** it is refused on the server.

---

### User Story 5 - The system runs locally with seed users (Priority: P5)

The developer (and anyone running the demo) starts the whole system locally with a
documented short sequence of commands. The data structure is created and upgraded through
versioned, repeatable steps. Three fictional seed users exist: one per role.

**Why this priority**: required for development and the final presentation, but delivers no
user-facing behaviour on its own.

**Independent Test**: on a clean machine with the prerequisites installed, follow the README,
and sign in as each seed user within 10 minutes.

**Acceptance Scenarios**:

1. **Given** a clean checkout, **When** the documented start steps are followed, **Then** the
   system is reachable in a browser and the data structure is at the latest version.
2. **Given** the seed step has already run, **When** it runs again, **Then** no duplicate
   users are created.
3. **Given** the seed data, **When** it is inspected, **Then** all names are fictional.

### Edge Cases

- The last active managing partner cannot be disabled or demoted (the firm would lose the only
  role that can grant that role and decide conflicts).
- A user cannot disable themselves or change their own role.
- Usernames are unique regardless of letter case; creating or renaming to a taken username is
  refused with a clear message.
- A role change takes effect on the user's next request; no fresh sign-in is needed.
- A disabled user who tries to sign in gets the same generic error as a wrong password, and
  the attempt is recorded.
- Failed sign-ins for an unknown username are still recorded and still count toward the
  rate limit for that username.
- Two admins edit the same user at the same moment: one change wins, the other is refused as
  stale, and the user is asked to reload; both are not silently merged.
- A session that has been idle for longer than the idle limit is treated as signed out.
- The audit view with no entries matching a filter shows an empty-state message in Hebrew.
- Hebrew names with mixed Hebrew and English characters display correctly in RTL layouts.

## Requirements *(mandatory)*

### Functional Requirements

**Sign-in and sessions**

- **FR-001**: The system MUST require sign-in with username and password for every screen and
  action except the sign-in screen itself.
- **FR-002**: The system MUST store passwords only in a one-way, salted, slow hashed form; no
  one can read a stored password.
- **FR-003**: Passwords MUST be at least 12 characters long.
- **FR-004**: Failed sign-in responses MUST NOT reveal whether the username exists, is
  disabled, or the password was wrong.
- **FR-005**: The system MUST refuse sign-in attempts for a username after 5 failures within
  15 minutes, until the window passes.
- **FR-006**: Sessions MUST NOT be readable by page scripts and MUST only travel over secure
  connections outside local development.
- **FR-007**: Sessions MUST end on sign-out, after 8 hours of inactivity, and immediately when
  the user is disabled.
- **FR-008**: Every request MUST re-check that the user still exists, is active, and their
  current role, so disabling and role changes take effect on the next request.

**Users and roles**

- **FR-009**: The system MUST support exactly three roles: managing partner, admin, lawyer.
- **FR-010**: Admins and managing partners MUST be able to create users (full name in Hebrew,
  username, initial password, role) and edit name and username.
- **FR-011**: Admins and managing partners MUST be able to disable and re-enable users. The
  system MUST NOT offer any way to delete a user.
- **FR-012**: Only a managing partner MAY grant the managing-partner role, or edit, disable or
  change the role of a managing partner.
- **FR-013**: The system MUST refuse to disable or demote the last active managing partner.
- **FR-014**: Users MUST NOT be able to disable themselves or change their own role.
- **FR-015**: Users MUST be able to change their own password by entering the current one;
  admins and managing partners MUST be able to set a new password for a user they may
  manage.
- **FR-016**: Usernames MUST be unique, ignoring letter case.
- **FR-017**: Lawyers MUST NOT be able to view or change user accounts other than changing
  their own password.

**Access decision**

- **FR-018**: Every permission decision MUST be made by one central decision point that
  takes the user, the action and the target, and answers allow or deny.
- **FR-019**: The decision MUST deny any action, role or user state it does not explicitly
  allow, and MUST deny all actions for disabled or signed-out users.
- **FR-020**: Permission MUST be enforced on the server for every request; screens may hide
  controls but never act as the only protection.
- **FR-021**: The role matrix MUST record the full matrix from design doc section 12,
  including actions for later features (intake, opening cases, assignments, conflict
  decisions, documents, AI summary, audit view), with case-scoped actions for lawyers marked
  as "only on assigned cases" for later features to enforce.

**Audit**

- **FR-022**: The system MUST record an audit entry for: sign-in success, sign-in failure,
  sign-in refused by rate limit, sign-out, user creation, user edit, role change, disable,
  re-enable, password change or reset, and every refused permission check.
- **FR-023**: Each audit entry MUST include the acting user (or the attempted username for
  failed sign-ins), the action, the target type and identifier, the outcome, the time, and
  the relevant before/after values for changes. Entries MUST NOT contain passwords.
- **FR-024**: A sensitive action and its audit entry MUST be saved together or not at all; if
  the entry cannot be saved, the action MUST fail and the user MUST see an error.
- **FR-025**: The system MUST NOT offer any way to edit or delete audit entries, and the
  stored log MUST reject changes and deletions even when attempted directly, outside the
  application's screens.
- **FR-026**: Only the managing partner MAY view the audit log, newest first, filtered by
  acting user, action type and date range, with pages of 50 entries.

**Interface and running**

- **FR-027**: All screens in this feature MUST be in Hebrew with right-to-left layout.
- **FR-028**: The system MUST be startable locally from a clean checkout by following a short
  documented sequence, with data structure changes applied through versioned, repeatable
  steps.
- **FR-029**: A repeatable seed step MUST create one demo user per role and MUST NOT
  create duplicates when run again. *(Amended 2026-12-13: the demo users carry the team members'
  own names, at their request; all case and client data stays fictional.)*

### Key Entities

- **User**: a person who signs in. Full name, username (unique, case-insensitive), password
  (hashed), role, status (active / disabled), created and updated times. Never deleted.
- **Role**: one of managing partner, admin, lawyer. Fixed set; not editable in the app.
- **Session**: a signed-in period for one user; ends on sign-out, idle timeout or disable.
- **Permission rule**: an entry in the role matrix: role + action (+ scope such as "assigned
  cases only") → allow. Anything not listed is denied.
- **Audit entry**: who, what, target, outcome, when, before/after values. Insert only.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Each of the three seeded users can sign in and reach the home screen in under
  30 seconds.
- **SC-002**: An admin can create a new lawyer account in under 1 minute.
- **SC-003**: 100% of the actions in this feature, tried as each role plus signed-out and
  disabled users, match the role matrix in the automated permission suite.
- **SC-004**: 100% of the sensitive actions listed in FR-022 produce exactly one audit
  entry; 0 sensitive actions succeed when the audit write is made to fail.
- **SC-005**: 0 audit entries can be changed or deleted, through the application or directly
  against the stored data.
- **SC-006**: A disabled user is refused on their very next request (0 further successful
  requests).
- **SC-007**: A new developer can start the system and sign in as each seed user within 10
  minutes by following the README.
- **SC-008**: All screens in this feature pass a manual RTL review with no misaligned or
  left-to-right layouts.

## Assumptions

- Technology follows the constitution: Python/FastAPI backend, React + TypeScript frontend,
  PostgreSQL, Alembic migrations, Docker Compose for local running. These are constraints of
  the project, not requirements of this spec.
- Sign-in is username + password only. No single sign-on, no multi-factor, no self-service
  "forgot password" by email (no email sending in the MVP); an admin or managing partner
  resets passwords.
- Rate-limit values (5 failures / 15 minutes), idle timeout (8 hours), minimum password length
  (12) and audit page size (50) are working defaults and may be tuned in planning.
- Admins may create other admins and may manage other admins (not managing partners). The
  role matrix otherwise follows design doc section 12 (A4).
- Refused permission checks are audited because they can reveal IDOR attempts (I7).
- Audit entries are kept indefinitely (A10); audit log export is out of scope.
- The demo runs on one local machine; production deployment, HTTPS setup and backups are out
  of scope for this feature.
- The seed users are fictional and their initial passwords are documented for the demo only.
- No real client data is used.
