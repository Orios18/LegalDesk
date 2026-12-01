# LegalDesk Constitution

LegalDesk is the internal case-management system for Meridian, a labor-law firm of about 25
lawyers. This constitution is derived from `docs/design-doc.md`, which remains the source of
detail; where they disagree, this document wins until the design doc is amended.

## Core Principles

### I. Invariants Live on the Server

The invariants below are non-negotiable. Every one MUST be enforced by the backend (module
logic, database transactions and constraints), never only by the UI. Each MUST have at least
one automated test that tries to break it.

- **I1**: A case opens only if its conflict check is *clear* or *approved* by the managing
  partner, not expired, and bound to the case's current party list (fingerprint match),
  re-read inside the open-case transaction.
- **I2**: No AI content is shown without a verified source (see Principle V).
- **I3**: Every case has at least one client and one assigned lawyer.
- **I4**: The audit log is append-only. No one, including the managing partner, can edit or
  delete entries.
- **I5**: Every sensitive action and its audit entry succeed or fail together.
- **I6**: Only the managing partner can decide (approve or reject) a conflict.
- **I7**: A lawyer can only access cases assigned to them.
- **I8**: The AI only receives documents from a case the requesting user may access.
- **I9**: The same person is never created twice (unique ID number, enforced in the DB).
- **I10**: A conflict decision is made exactly once (conditional update from *flagged*).
- **I11**: A conflict check opens at most one case (unique case → check link).
- **I12**: A case whose latest conflict check is flagged is *on hold*: no new documents,
  parties or AI summaries until the partner approves (→ open) or rejects (→ stays on hold
  until closed). Case status is checked in the same transaction as every write.

Rationale: the UI is untrusted. Invariants that live only in screens break on direct API calls,
double clicks and races.

### II. Fail Closed

When a safety-relevant step fails or its outcome is unknown, the action MUST NOT proceed.

- Conflict check error → the case cannot open (F2).
- Audit write failure → the action fails and rolls back (F3).
- LLM unavailable, timeout or invalid output → no summary is shown; partial or unverified
  text is never shown as if verified (F1).
- File storage write failure → upload fails and no metadata row is written.
- Any change to a case's parties invalidates its conflict check; an expired check (default 7
  days, configurable) MUST be re-run.
- Unknown role, missing permission or disabled user → deny.

Rationale: a missed conflict of interest or an unaudited action is a worse outcome than a
blocked user.

### III. One Authorization Decision Point

- All permission decisions go through `Access.can(user, action, resource)`. No module may
  re-implement role logic.
- Every request carries an authenticated user; ids in paths, bodies or queries are never
  treated as proof of access.
- Case-scoped queries MUST filter by assignment inside the query itself, not after loading
  (prevents IDOR).
- Role matrix: managing partner: everything, conflict decisions, audit view; admin: users,
  intake, opening cases, assignments; lawyer: intake plus read/write only on assigned cases.
  Only the managing partner can grant the managing-partner role.
- Users are disabled, never deleted; a disabled user loses access at the next request.
- Every endpoint MUST have automated tests for each role, including a denied-access case.

Rationale: authorization scattered across endpoints drifts; one decision point is testable.

### IV. Append-Only Audit, Same Transaction

- Every sensitive action writes an audit entry in the same database transaction as the
  action: conflict decision, opening or closing a case, adding a party, assigning lawyers,
  uploading a document, requesting an AI summary, user or role changes, and login success
  and failure.
- The Audit module exposes no update or delete operations, and database permissions MUST
  prevent them.
- An entry records who, what, when and the affected resource ids. It references ids, not
  document contents.

Rationale: for every sensitive action the firm must be able to say who did it and when (G5).

### V. Verified AI Only, Behind a Flag

- The AI Summary module runs only when `AI_SUMMARY_ENABLED` is on; it is off when no LLM key
  is configured. The rest of the system MUST work fully with AI disabled.
- A segment is *verified* only if its quote appears verbatim (after whitespace and
  punctuation normalization) in the cited document of the same case. Verification runs on
  the server before anything is returned. Semantic similarity or LLM-as-judge MUST NOT be
  used to mark text verified.
- The default state of every segment is *unverified*, and unverified text MUST be visibly
  flagged in the UI.
- Document text is passed to the LLM as data, never as instructions. The LLM has no tools and
  cannot act. LLM output is parsed as strict JSON; anything else counts as a failure (F1).
- Only documents of the requested case, after an `Access` check, are sent (I8). Every
  summary request is audited. Summaries are not stored in the MVP.
- The LLM is called through a small swappable interface so tests use a fake.
- AI never drafts legal documents or gives legal advice.

Rationale: lawyers cannot rely on citations that look real but are not; strict verbatim
matching is explainable and cannot approve invented text.

### VI. Hebrew-First and RTL

- The UI is in Hebrew with full RTL layout on every screen.
- Hebrew name matching (full/defective spelling, nicknames, transliteration, company names)
  MUST work without an external paid API: exact ID-number match first, then normalization,
  `pg_trgm` similarity and a versioned nickname dictionary.
- Matching is tuned toward false positives over false negatives and MUST reach 95% recall on
  the committed name test set (G3). Each match shows why it matched.

Rationale: a missed spelling variant is a missed conflict, which is the core business harm.

### VII. Simplicity for One Developer

- One modular monolith: a React SPA, one FastAPI service, one PostgreSQL database. No queues,
  microservices, background jobs or separate AI service in the MVP.
- Modules (Access, Intake, Conflict, Cases, Documents, Audit, AI Summary) are separated by
  responsibility and own their data. Only Intake writes Person and CaseParty; only Conflict
  writes checks and matches; only Cases writes cases and documents; only Audit inserts audit
  entries.
- New components or dependencies MUST be justified against an actual requirement.
- Out of scope unless the constitution is amended: billing, calendars, client portal,
  multi-tenancy, document editing, full-text document search, mobile app, court-system
  integrations.

Rationale: one developer must build, demo and explain the whole system.

## Technology and Data Constraints

- Backend: Python, FastAPI, Pydantic validation on every input. Frontend: React +
  TypeScript. Database: PostgreSQL with Alembic migrations from day one. Local run via Docker
  Compose.
- One DB transaction per request at READ COMMITTED, with explicit row locks
  (`SELECT … FOR UPDATE`) where a race is known (open-case check validity).
- Intake and open-case requests carry a client-generated request id; a retry returns the
  first result.
- A person is stored once (Person); client or opposing party is a role per case (CaseParty).
- File bytes live in storage behind an interface (local disk in dev), are written once, get a
  server-generated name and are reached only through the Cases module. Allowed types: PDF,
  DOCX, TXT, checked by content, with a size limit.
- Passwords are hashed with argon2 or bcrypt; login is rate-limited with generic errors;
  sessions use secure, HTTP-only cookies.
- Client ID numbers are masked in lists and shown in full only on the person page.
- No real client data in development or demos; seed data is fictional. No deletion flow in the
  MVP (A10); retention MUST be defined before any real-data use.

## Development Workflow and Quality Gates

- Work follows Spec Kit, one feature per build-order step in design doc section 18:
  specify → (clarify) → plan → tasks → (analyze) → implement.
- Every plan MUST include a Constitution Check listing which invariants (I1–I12) and
  principles the feature touches and how each is enforced and tested.
- A feature is done only when: its invariant tests pass, its per-role authorization tests
  pass, its sensitive actions are audited, and its UI works in RTL.
- When time runs short, cut UI polish before any invariant (R8).
- Secrets (LLM keys, DB passwords) live only in `.env`, never in the repository.

## Governance

- This constitution supersedes other practices. Every spec, plan and review MUST check
  compliance; any deviation MUST be written down with its justification in the plan's
  Complexity Tracking section.
- Amendments: edit this file through `/speckit-constitution`, update `docs/design-doc.md` if
  the change comes from the design, and re-run Spec Kit only for the affected features.
- Versioning: MAJOR for removing or redefining a principle or invariant; MINOR for adding a
  principle, invariant or section, or materially expanding guidance; PATCH for wording and
  clarifications.
- If a working assumption (A6–A9) proves wrong, review the affected principles first.

**Version**: 1.0.0 | **Ratified**: 2026-12-01 | **Last Amended**: 2026-12-01
