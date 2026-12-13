# LegalDesk Constitution

LegalDesk is the internal case-management system for Meridian, a labor-law firm of about 25
lawyers. This constitution is derived from `docs/design-doc.md`, which remains the source of
detail; where they disagree, this document wins until the design doc is amended.

**Scope (since 2.0.0)**: the professor's final brief (`docs/Legal_Desk_Project_Kinneret.pdf`)
defines the MVP. It consists of Feature 001 Foundation (sign-in, users and roles, Access, Audit)
and Feature 002 Case Q&A Assistant (two fictional cases A-101 and B-202, a case knowledge base,
per-case retrieval, an MCP meeting lookup, a public-sources knowledge base and seven acceptance
tests). The old features Intake, Conflict, Cases, Documents, re-check and AI Summary are out of the
MVP. Rules below marked *dormant* apply again only if one of those features returns.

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

Dormant since 2.0.0: I1, I3, I6, I9, I10, I11 and I12 (their features are out of the MVP).
Active: I2 and I8 (as redefined by Principle V), I4, I5 and I7. For the mock cases, I7 is
enforced through the lawyer assignments in the mock case registry.

Rationale: the UI is untrusted. Invariants that live only in screens break on direct API calls,
double clicks and races.

### II. Fail Closed

When a safety-relevant step fails or its outcome is unknown, the action MUST NOT proceed.

- Conflict check error → the case cannot open (F2).
- Audit write failure → the action fails and rolls back (F3).
- LLM unavailable, timeout or invalid output → no answer is shown; partial or unverified
  text is never shown as if verified (F1).
- MCP meeting lookup unavailable → the answer says the meeting could not be retrieved; it never
  guesses a meeting or reuses an old value.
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

### V. Sourced AI Answers Only, Behind a Flag

- The Assistant module runs only when `ASSISTANT_ENABLED` is on; it is off when no LLM key is
  configured. The rest of the system MUST work fully with the assistant disabled.
- An answer is built only from passages retrieved from the selected scope (one case, or the
  public-sources collection) and, for case questions, the MCP meeting lookup. Model memory and
  general knowledge MUST NOT be used as a source. Every answer part names its source, or says
  explicitly that no source was found.
- Retrieval MUST filter by the selected case before ranking, so no passage of another case
  reaches the LLM (I8). Case documents and public sources live in separate collections and are
  never mixed in one answer.
- Precedence between conflicting documents follows signature status and explicit override
  clauses. An unsigned draft is never binding. Recency alone MUST NOT decide precedence.
- A part is *verified* only if its quote appears verbatim (after whitespace and punctuation
  normalization) in the cited passage. Verification runs on the server before anything is
  returned. Semantic similarity or LLM-as-judge MUST NOT be used to mark text verified. The
  default state of every part is *unverified*, and unverified text MUST be visibly flagged.
- Passage text and the question are passed to the LLM as data, never as instructions. The LLM
  has no tools and cannot act: the backend, not the model, calls the MCP tool at question time.
  LLM output is parsed as strict JSON; anything else counts as a failure (F1, fail closed).
- Every question is audited (who, when, scope). Question text, answers and document content
  are not stored in the MVP.
- The LLM is called through a small swappable interface so tests use a fake.
- AI never drafts legal documents or gives legal advice.

Rationale: lawyers cannot rely on citations that look real but are not; strict verbatim
matching is explainable and cannot approve invented text, and filtering before ranking makes a
cross-client leak impossible rather than unlikely.

### VI. Hebrew-First and RTL

- The UI is in Hebrew with full RTL layout on every screen.
- *Dormant since 2.0.0 (Conflict feature out of the MVP), the next two bullets:*
- Hebrew name matching (full/defective spelling, nicknames, transliteration, company names)
  MUST work without an external paid API: exact ID-number match first, then normalization,
  `pg_trgm` similarity and a versioned nickname dictionary.
- Matching is tuned toward false positives over false negatives and MUST reach 95% recall on
  the committed name test set (G3). Each match shows why it matched.

Rationale: a missed spelling variant is a missed conflict, which is the core business harm.

### VII. Simplicity for One Developer

- One modular monolith: a React SPA, one FastAPI service, one PostgreSQL database. No queues,
  background jobs or separate AI service in the MVP.
- Exactly one extra process is allowed: the MCP server for the mock case-management system. It
  exposes a single read tool, `get_next_meeting(case_id)`, and reads the mock meeting data at
  call time. Meetings are changed in that data, never through the tool. This is mock data for the
  brief, not a calendar integration.
- MVP modules (Access, Audit, Assistant, plus the knowledge base and the mock case registry) are
  separated by responsibility and own their data. Only Audit inserts audit entries. The dormant
  module rules (only Intake writes Person and CaseParty; only Conflict writes checks and
  matches; only Cases writes cases and documents) apply again if those modules return.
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

- Work follows Spec Kit, one feature per build-order step (Feature 001 Foundation, then Feature
  002 Case Q&A Assistant): specify → (clarify) → plan → tasks → (analyze) → implement.
- Submission rules from the brief: `README.md`, `spec.md`, `plan.md`, `sources.md` and
  `test-results.md` sit at the repository root. The spec and plan are committed in their own
  commit before implementation code. `test-results.md` reports every acceptance test, failures
  included. At submission the repository is public and contains no secrets, real client data or
  private documents.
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

**Version**: 2.0.0 | **Ratified**: 2026-12-01 | **Last Amended**: 2026-12-13
