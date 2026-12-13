# Design Doc — LegalDesk

> Created with "Building a Design File from Scratch with an AI Partner" (XPERIENCE, Guide 01).
> Status: Complete draft — all sections filled. Checkpoint A skipped: Q1–Q4 replaced by working assumptions A6–A9 (revisit if Rami answers differently). Ready for Spec Kit.
> Author: Ori Azuviv · Created: 2026-11-25 · Last updated: 2026-12-01

## 1. Problem Statement
Lawyers at Meridian (~25 lawyers, one labor-law firm) cannot get a reliable, single
view of a case: client and case information is scattered across Drive, email and
shared folders. Conflict-of-interest checks are not done systematically, so a
conflict can be missed — especially when the same person appears under different
Hebrew spellings. Lawyers also cannot safely use AI help, because AI tools produce
citations and links that look real but are not.

**Success conditions**
1. All information about a case is in one place; a lawyer finds a case in under 30 seconds.
2. A case cannot be opened without a completed conflict-of-interest check.
3. The conflict check catches similar Hebrew name variants (e.g. כהן/כוהן, יצחק/איציק) — target: 95% on a test set.
4. No AI-generated content is shown without a verified source; unverified content is clearly flagged.
5. For every sensitive action, it is possible to know who did it and when.

## 2. Goals
- G1: All information about a case is in one place; a lawyer finds a case in under 30 seconds.
- G2: A case cannot be opened until a conflict-of-interest check is completed.
- G3: The conflict check catches similar Hebrew name variants (target: 95% on a test set).
- G4: No AI-generated content is shown without a verified source; unverified content is clearly flagged.
- G5: For every sensitive action, it is possible to know who did it and when.

## 3. Non-Goals
- Billing, invoicing or time tracking.
- Calendar, court-date or deadline management.
- A client-facing portal (internal users only).
- Multiple firms / multi-tenancy (one firm only).
- Full document management (editing, versioning) — documents are attached, not edited.
- Full-text search across document contents (candidate for the RAG extension, not the core).
- Mobile app.
- Integration with court systems (Net HaMishpat) or external legal databases.
- AI that drafts legal documents or gives legal advice.

## 4. Context and Constraints
### Technical
- Backend: Python (FastAPI); Frontend: React + TypeScript; DB: PostgreSQL.
- Hebrew UI, full RTL support.
- Hebrew name matching must work without an external paid API.
### Product
- Three roles: managing partner, admin, lawyer.
- The conflict check is a hard gate before opening a case.
### Operational
- Built and run by one developer; must be demoable locally.
- Hidden constraint: "one developer" rules out any component that is not strictly needed (queues, microservices, a separate AI service).
### Organizational
- Course assignment: built with Spec Kit; the final product is presented.
- Must be extended later with MCP and/or RAG (requirements doc pending).

## 5. Facts
- System name is LegalDesk; client is Meridian, a labor-law firm, ~25 lawyers — source: lecture (2026-11-24)
- Case info today is scattered across Drive, email and shared folders — source: lecture
- Core features: client intake, conflict check (incl. similar Hebrew names), opening cases — source: lecture demo
- Three roles: managing partner, admin, lawyer — source: lecture demo
- Hebrew UI — source: lecture demo
- Built with the full Spec Kit process and presented at the end — source: lecture
- Will be extended with MCP and/or RAG — source: lecture (exact scope pending)
- Stack: Python (FastAPI) + React + PostgreSQL — source: Ori (decided)
- One firm only — source: Ori (decided)
- Audit log is part of the core — source: Ori (decided)
- AI assistance is part of the core and must show verified sources only — source: Ori (decided)
- "Verified" = the quoted text appears verbatim in the cited document — source: Ori (decided, Q6)

## 6. Assumptions
- A1: The core AI feature is a case summary with citations linked to case documents. ⚠️ correctness
- A2: When a conflict is found, the managing partner approves or rejects; the case cannot open without that decision. ⚠️ correctness, security
- A3: Documents are stored in the system (not just Drive links), because A1 needs their content. ⚠️ security — carries the most architectural weight: if false, the AI feature moves to the extension.
- A4: Permissions — managing partner: everything + conflict approval; admin: users and intake; lawyer: only cases assigned to them. ⚠️ security
- A5: "Conflict" = a new client or opposing party matches an existing client or opposing party in any case. ⚠️ correctness
- A6: Solo work is allowed. _(replaces Q1)_
- A7: The extension will be RAG over case documents and/or an MCP server exposing read-only case tools. The core is built so either can be added without changing it: documents are stored in the system (A3), and every read goes through Access. _(replaces Q2)_
- A8: The requirements doc will not change the core (intake → conflict check → open case). If it does, re-run `/speckit-specify` for the affected feature only. _(replaces Q3)_
- A9: An external LLM API (Claude API) may be called from the backend. The AI Summary module sits behind a feature flag, so the core works fully with AI disabled. ⚠️ security (case content leaves the system) _(replaces Q4)_
- A10: In the MVP, documents and client data are kept indefinitely; no deletion flow. Retention is revisited before any real-data use. _(working answer to Q5)_

## 7. Open Questions
| # | Question | Why it matters | Owner | Blocking |
|---|---|---|---|---|
| Q1 | Can the project be submitted solo (not in a pair)? | Sets the whole scope | Rami | Skipped — working assumption A6 |
| Q2 | Is the extension MCP **or** RAG, or both? | Shapes AI and document architecture | Rami | Skipped — working assumption A7 |
| Q3 | When is the requirements doc out, and will it change the core? | May require re-planning | Rami | Skipped — working assumption A8 |
| Q4 | Is an external LLM API (OpenAI / Claude) allowed inside the system? | Without it there is no AI in the core | Rami | Skipped — working assumption A9 |
| Q5 | How long are documents and client data kept? | Privacy / retention | Ori | no — working answer A10 |
| Q6 | What does "verified source" mean? | Defines invariant I2 | Ori | Resolved — see Facts |
| Q7 | If a re-check on an already-open case is flagged, does the case stay open, get frozen, or go to partner review? | Case lifecycle and I1 for open cases | Ori | Resolved — case goes **on hold** until the partner decides (see I12) |

**Checkpoint A was skipped.** The message below was not sent. Q1–Q4 are covered by assumptions A6–A9.
**Draft message to Rami (not sent):**
> היי רמי, אני עובד על LegalDesk ויש לי כמה שאלות לפני שאני מתחיל את התכנון:
> 1. אפשר להגיש את הפרויקט לבד, לא בזוג?
> 2. ההרחבה צריכה להיות MCP **או** RAG, או גם וגם?
> 3. מתי יוצא מסמך הדרישות, והאם הוא ישנה את הבסיס (קליטה, ניגוד עניינים, פתיחת תיק)?
> 4. מותר להשתמש ב־API של LLM חיצוני (OpenAI/Claude) בתוך המערכת?

## 8. Actors and Workflows
**Actors:** Managing partner · Admin · Lawyer · Conflict-check service · External LLM · Audit log

### User-facing
**W1 — Client intake**
- Trigger: admin or lawyer submits the intake form (client + opposing parties).
- Steps: validate → create client record (status *pending check*) → start W2.
- State changes: new client → *pending check*.

**W2 — Conflict check**
- Trigger: W1, or W8 (new party added to an existing case).
- Steps: normalize Hebrew names → fuzzy-match against all clients and opposing parties → result: clear / potential matches.
- State changes: check → *clear* | *flagged*.
- Note: a check is bound to the exact party list and has an expiry; any change to the parties invalidates it.

**W3 — Conflict decision**
- Trigger: a check is *flagged*.
- Steps: managing partner reviews matches → approve or reject, with a reason.
- State changes: *flagged* → *approved* | *rejected*.

**W4 — Open case**
- Trigger: admin or lawyer, after W2/W3.
- Steps: verify the check is *clear*/*approved*, still valid, and matches the current party list → create case → assign lawyer(s).
- State changes: case → *open*.

**W5 — Upload document to case**
- Trigger: an assigned lawyer, admin or managing partner uploads a file to an open case.
- Steps: authorize → validate type (PDF, DOCX, TXT) and size → store bytes → extract text (for W6) → write metadata row + audit entry.
- State changes: document → *attached*.

**W6 — AI case summary**
- Trigger: lawyer requests a summary.
- Steps: collect case documents → send to LLM → receive summary with citations → verify each citation against the documents → show verified parts; flag unverified parts.
- Dependencies: external LLM (A9; behind a feature flag).

**W7 — User management (admin)**
- Trigger: admin creates, edits or disables a user, or changes a role.
- Steps: authorize → apply change → audit entry. Users are disabled, never deleted.
- Note: only the managing partner can grant the managing-partner role.

### Internal
- **W8 — Re-check:** adding a party to an open case re-runs W2. If the result is *flagged*, the case goes *on hold* until the partner decides (Q7 → I12).
- **W9 — Audit write:** every sensitive action writes an audit entry.

### Failure flows
- **F1 — LLM unavailable / timeout:** no summary shown; never show partial unverified text.
- **F2 — Conflict check fails:** the case cannot open (fail closed).
- **F3 — Audit write fails:** the action itself fails (fail closed).

## 9. Invariants
### Business
**I1 — A case opens only if its conflict check is clear or approved by the managing partner.**
Break: API call bypassing the UI; check done before parties were edited. Protection: server-side gate; check bound to the exact party list + expiry.

**I2 — No AI content is shown without a verified source.**
Break: the LLM paraphrases a quote; verifier bug. Protection: verify server-side before returning (verbatim match, see Q6); default = flagged as unverified.

### Data integrity
**I3 — Every case has at least one client and one assigned lawyer.**

**I4 — The audit log is append-only. No one, including the managing partner, can edit or delete entries.**
Protection: no update/delete endpoints; DB-level permissions.

**I5 — Every sensitive action and its audit entry succeed or fail together.**
Protection: same DB transaction.

### Authorization
**I6 — Only the managing partner can approve a conflict.**

**I7 — A lawyer can only access cases assigned to them.**
Break: guessing a case ID in the URL (IDOR). Protection: authorization check on every query, server-side; consider PostgreSQL RLS.

**I8 — The AI only receives documents from a case the requesting user may access.**

### Concurrency
**I9 — The same person is not created twice as two clients.**
Break: two intakes of the same person at the same moment → duplicate + missed conflict. Protection: unique constraint on ID number + transaction.

**I10 — A conflict decision is made exactly once.**
Protection: conditional status update (*flagged* → *approved*/*rejected*).

**I11 — A conflict check opens at most one case.** _(added in Step 10)_
Break: double-click on "Open case", or a client retry. Protection: unique link from case to check.

**I12 — A case whose latest conflict check is flagged is on hold: no new documents, parties or AI summaries until the managing partner approves (→ open) or rejects (→ case stays on hold until it is closed).** _(added in Step 12, resolves Q7)_
Protection: the Cases module checks the case status inside the same transaction as every write.

### Tenant isolation
N/A — one firm only (see Non-Goals).

---

## 10. Proposed Architecture
**Shape:** one modular monolith — a React SPA + one FastAPI service + one PostgreSQL database.
Modules are separated by responsibility inside the same service, not as separate services (constraint: one developer).

**Web UI (React + TypeScript, RTL)**
- Responsibility: screens for intake, conflict review, cases, documents, users.
- Contract notes: holds no business rules; every rule is re-checked on the server.

**API layer (FastAPI)**
- Responsibility: authentication, input validation, routing to modules.
- Contract notes: no business logic; every request carries an authenticated user.

**Access module**
- Responsibility: users, roles, and the single authorization decision `can(user, action, resource)`.
- Inputs: user + action + resource. Outputs: allow / deny.
- Contract notes: the only place permissions are decided (protects I6, I7, I8). Every module calls it; none re-implements it.

**Intake module**
- Responsibility: clients and parties (client / opposing party), W1.
- Outputs: client record in *pending check*; triggers the Conflict module.
- Contract notes: unique ID number per person (I9).

**Conflict module**
- Responsibility: Hebrew name normalization, matching, check records, partner decisions (W2, W3, W8).
- Inputs: a party list. Outputs: check {id, status, matches, party-list fingerprint, expires_at}.
- Contract notes: `decide(check, approve|reject, reason)` succeeds only once (I10) and only for the managing partner (I6). Can fail with: already decided / unauthorized / check expired.

**Cases module**
- Responsibility: opening cases, assigning lawyers, attaching documents (W4, W5).
- Inputs: case draft + check id. Outputs: open case.
- Contract notes: opens a case only if the check is *clear*/*approved*, not expired, and its fingerprint matches the current party list (I1). At least one client and one lawyer (I3). Can fail with: check invalid / unauthorized / missing client or lawyer.

**Documents storage**
- Responsibility: file contents (local disk in dev) + metadata rows in PostgreSQL (per A3).
- Contract notes: files are reached only through the Cases module, never by direct path.

**Audit module**
- Responsibility: append-only record of sensitive actions (W9).
- Contract notes: written in the same DB transaction as the action; if it fails, the action fails (I4, I5, F3). No update or delete operations exist.

**AI Summary module** _(per A9; disabled by a feature flag if no LLM key is configured)_
- Responsibility: W6 — build the prompt from a case's extracted document text, call the LLM, verify every citation, return the result.
- Inputs: user + case id. Outputs: list of segments `{text, citation: {document_id, quote}, verified: bool}`.
- Contract notes: asks Access before reading any document (I8). The LLM is asked to return JSON with an exact quote per claim. The **verifier** runs server-side: a segment is verified only if its quote appears verbatim (after whitespace/punctuation normalization) in the cited document of the same case (I2, Q6). Anything else is returned as *unverified* and flagged in the UI. Can fail with: LLM unavailable/timeout (F1: nothing shown), case on hold (I12), unauthorized.
- The LLM client is a small interface (`summarize(documents) -> raw segments`), so the provider can be swapped and a fake can be used in tests.
- Summaries are **not stored** in the MVP: generated on request, and each request writes an audit entry.

**PostgreSQL** — single source of truth for everything except file bytes.

**Interaction summary:** The UI calls the API. The API authenticates and passes the request to a module. Every module asks Access before acting. Intake creates parties and calls Conflict. Cases asks Conflict whether a check is still valid before opening a case. Every sensitive action and its Audit entry commit in one transaction.

**Key design choices**
- Modular monolith rather than services (one developer, one firm).
- Authorization in one module, enforced on the server (I6–I8).
- Invariants enforced in DB transactions and constraints, not in the UI.
- A conflict check is a small state machine bound to an exact party list.

**Unresolved complexity (Step 9 interrogation)**
- The Conflict module carries the hardest unresolved part: Hebrew name matching (full/defective spelling — כוהן/כהן, nicknames — יצחק/איציק, Hebrew↔English transliteration, company names). Proposed approach: exact ID-number match + normalization rules + PostgreSQL trigram similarity + a small nickname dictionary. The similarity threshold is an open decision and needs a test set (G3).
- The AI Summary module depends on the LLM reliably returning exact quotes. If it often paraphrases, most segments will be flagged. That is safe (I2), but less useful. Measure it on sample documents early.

## 11. Data Ownership and State Model
**Key modeling choice:** a human or company is stored once, as a **Person**. Being a client or an opposing party is a *role in a case* (CaseParty), not a separate record. This is what makes the conflict check possible: the same Person can be a client in one case and an opposing party in another.

| Entity | Source of truth | Mutated by | Read by | Derived state | Lifecycle |
|---|---|---|---|---|---|
| User | PostgreSQL | Access (admin actions) | Access, all modules | — | active → disabled (never deleted; audit refers to it) |
| Person (human or company) | PostgreSQL | Intake only | Conflict, Cases, UI | Normalized name forms (computed on write) | created → updated (name/ID fixes are audited) |
| CaseParty (person + case + role) | PostgreSQL | Intake (on intake), Cases (adding a party to an open case, via Intake) | Conflict, Cases | Party-list fingerprint per case | added → removed (soft, audited) |
| ConflictCheck | PostgreSQL | Conflict only | Cases, UI | "Valid" = status ∈ {clear, approved} AND not expired AND fingerprint matches current parties | running → clear \| flagged → approved \| rejected; any → invalidated (parties changed) |
| ConflictMatch | PostgreSQL | Conflict only (written once, with the check) | Partner review UI | — | Snapshot — kept as evidence, never edited |
| Case | PostgreSQL | Cases only | UI, AI Summary | — | open ⇄ on_hold → closed (on_hold when a re-check is flagged, I12) |
| CaseAssignment (lawyer ↔ case) | PostgreSQL | Cases (admin / partner) | Access (for I7) | — | assigned → unassigned |
| Document (metadata + extracted text) | PostgreSQL | Cases only | UI, AI Summary | Extracted text (computed on upload) | attached (no editing; no deletion in MVP, A10) |
| Document (file bytes) | Local disk (dev) | Cases only | Cases only | — | Written once, never modified |
| Nickname dictionary | Seed file in repo | Developer (not editable in the app in the MVP) | Conflict | — | Versioned with the code |
| AuditEntry | PostgreSQL | Audit only (insert only) | Partner (audit view) | — | Append-only, never changed |
| AI summary | Not stored (generated per request) | AI Summary | Requesting user only | Verified / unverified flag per segment | Ephemeral; the request itself is audited |

### Correctness risks found (Step 10 rescue)
- **Stale read:** a case is opened on a check that was valid when the screen loaded but not at submit time. → Cases re-reads check validity *inside* the open-case transaction.
- **Duplicate write:** double-clicking "Open case" creates two cases from one check. → A check can open **at most one case** (new invariant I11).
- **Duplicate write:** two intakes create the same Person twice. → Unique ID number (I9).
- **Conflicting update:** the partner approves a check while someone edits the party list. → Editing parties sets the check to *invalidated*; `decide` only succeeds on a check still *flagged* (conditional update). Whichever commits first wins.
- **Blurred authority:** both Intake and Cases touch parties. → Only Intake writes Person/CaseParty; Cases asks Intake to add a party, and that always triggers a re-check (W8).

### Where ownership is still blurred (Step 10 interrogation)
- When a re-check (W8) on an **already-open case** comes back *flagged*, what happens to the case? → Q7, resolved: the case goes *on hold* until the partner decides (I12).

## 12. Trust Boundaries and Security Notes
### Trust Entry Points
| Entry point | What is untrusted | Handling |
|---|---|---|
| Browser → API | Every request body, path id and query param | Pydantic validation; ids are never trusted as authorization (I7) |
| Login | Credentials | Password hashing (argon2/bcrypt), rate limit on login, generic error messages |
| File upload (W5) | File type, size, name, contents | Allow-list of types checked by content, size limit, server-generated storage name, never served from a guessable path |
| Uploaded document text → LLM | Text inside a document can contain instructions (prompt injection) | Document text is passed as data, never as instructions; LLM output is only shown after the verifier (I2); the LLM has no tools and cannot act |
| LLM response | Anything the model returns | Parsed as strict JSON; invalid output = F1 (nothing shown); every quote is verified |

### Authorization Enforcement
- One decision point: `Access.can(user, action, resource)` (Section 10). Every module calls it on the server; the UI only hides buttons.
- Role matrix (A4): managing partner: everything, plus conflict decisions (I6) and the audit view. Admin: users, intake, opening cases, assignments. Lawyer: read/write only on cases assigned to them (I7), plus intake.
- Case-scoped queries always filter by assignment in the query itself, not after loading (prevents IDOR). PostgreSQL RLS is a later hardening option, not MVP.
- Sessions: secure, HTTP-only cookie. Disabled users lose access at their next request.

### Tenant Isolation
N/A — one firm (Non-Goals). The only isolation is case-level (I7, I8).

### Sensitive Data / Privileged Operations
- Sensitive data: client ID numbers, case documents, conflict decisions. Lawyer–client privilege applies.
- Privileged operations (all audited, I5): conflict decision, opening/closing a case, adding a party, assigning lawyers, uploading a document, requesting an AI summary, user/role changes, login success and failure.
- ID numbers are shown masked in lists and in full only on the person page.
- Sending case text to an external LLM (A9) is the largest data-exposure risk. Mitigation: feature flag, use an API tier without training on inputs, send only the documents of the requested case, audit every call.

### Data Retention / Privacy
- MVP: keep everything (A10). No real client data is used in development or the demo; seed data is fictional.
- Before real use: define retention per data type and a deletion/anonymization flow that keeps the audit log intact (audit entries reference ids, not document contents).

## 13. Concurrency and Correctness Notes
| Race | Invariant | Protection |
|---|---|---|
| Two intakes of the same person | I9 | Unique constraint on ID number; second insert fails and the UI offers the existing Person |
| Double-click "Open case" | I11 | Unique `cases.conflict_check_id`; second insert fails cleanly |
| Check becomes invalid between screen load and submit | I1 | Validity (status, expiry, fingerprint) is re-read inside the open-case transaction with `SELECT … FOR UPDATE` on the check |
| Partner decides while parties are edited | I1, I10 | Editing parties invalidates the check; `decide` is `UPDATE … WHERE status = 'flagged'`; 0 rows = "already decided / invalidated" |
| Two partners or two tabs decide at once | I10 | Same conditional update; only one wins |
| Re-check flagged while a document is uploaded | I12 | Upload checks case status in the same transaction; on_hold → rejected |
| Action succeeds but audit write fails | I5 | Same transaction; rollback both |

- **Party-list fingerprint:** a hash of the sorted (person_id, role) pairs of the case draft. Stored on the check and recomputed when opening.
- **Check expiry:** 7 days (configurable). An expired check must be re-run; its matches stay as evidence.
- **Idempotency:** intake and open-case requests carry a client-generated request id; a retry with the same id returns the first result.
- **Transactions:** one DB transaction per request, at READ COMMITTED with explicit row locks where listed above. No background jobs in the MVP; the conflict check runs synchronously (fast enough at this scale, see 14).

## 14. Scalability and Multi-Tenancy Notes
- **Scale:** ~25 lawyers plus a few admins, likely under 10,000 people and a few thousand cases over years. One FastAPI process and one PostgreSQL instance are more than enough.
- **Conflict matching:** trigram (`pg_trgm`) GIN index on normalized names, so matching stays in milliseconds at this size. It runs synchronously in the request.
- **Search (G1, < 30 s):** indexed search by case number, client name (normalized) and ID number. Target: results in under 1 s.
- **Documents:** local disk in dev. The storage interface allows moving to object storage later without changing the Cases module.
- **AI summary:** the slowest call (LLM latency, several seconds). Synchronous with a timeout (e.g. 60 s) and a loading state. Very large cases may exceed the model's context; MVP limit: summarize up to N documents / M characters and say so in the UI. The RAG extension (A7) is the real answer.
- **Multi-tenancy:** not supported (Non-Goals). Adding it later would mean a `firm_id` on every table plus RLS, a major change, and that is accepted.

## 15. Risks and Failure Notes
| # | Risk | Impact | Likelihood | Mitigation |
|---|---|---|---|---|
| R1 | Hebrew name matching misses variants (false negatives) | Missed conflict, the core business harm | Medium | Test set of name pairs (G3, 95%); tune threshold toward more false positives; nickname dictionary; exact ID match first |
| R2 | Too many false positives | Partner fatigue, approvals become rubber-stamps | Medium | Rank matches by score; show why each matched; tune threshold on the test set |
| R3 | LLM paraphrases instead of quoting | Most segments flagged, feature feels useless | Medium | Strict JSON + "quote exactly" prompt; normalize whitespace/punctuation; measure early |
| R4 | LLM not allowed (A9 wrong) | AI feature removed | Low–Medium | Feature flag; the core does not depend on AI |
| R5 | Requirements doc changes the core (A8 wrong) | Re-planning | Medium | Spec Kit is per feature; re-run specify/plan for the affected feature only |
| R6 | Authorization bug (IDOR) | Lawyer sees a case not assigned to them | Medium | Single `Access.can`; filtered queries; automated tests per role per endpoint |
| R7 | Prompt injection in an uploaded document | Misleading summary | Low | LLM has no tools; output is verified against sources; unverified text is flagged |
| R8 | One developer, limited time | Scope not finished | High | Build order in Section 18; AI summary last; cut W7 polish before cutting I1–I12 |

**Failure behaviour (all fail closed):** F1 LLM down → no summary. F2 conflict check error → case cannot open. F3 audit write fails → the action fails. DB down → the whole app is unavailable (acceptable at this scale). File storage write fails → upload fails, no metadata row.

## 16. Alternatives Considered
| Decision | Chosen | Alternatives | Why not |
|---|---|---|---|
| System shape | Modular monolith | Microservices; separate AI service | One developer; no scaling need; more deployment work |
| Name matching | Normalization + `pg_trgm` + nickname dictionary + exact ID | Phonetic algorithms (Soundex/Metaphone); ML/embeddings; external API | Phonetic algorithms are built for English; ML needs training data; external paid API is excluded (Section 4) |
| People model | One Person + role per case (CaseParty) | Separate Client and OpposingParty tables | Conflict check would have to search and merge two tables; the same person can hold both roles |
| Authorization | One Access module in code | PostgreSQL RLS only; per-endpoint checks | RLS is harder to test and debug for a beginner; per-endpoint checks drift. RLS kept as later hardening |
| Citation verification | Verbatim quote match | Semantic similarity; LLM-as-judge | Both can approve paraphrased or invented text; verbatim is strict and explainable (Q6) |
| Document storage | Files on disk + metadata in DB | Drive links; bytes in PostgreSQL | Drive links cannot feed AI (A3); bytes in DB bloat backups |
| AI summary storage | Not stored, generated on request | Store summaries | Stored summaries go stale when documents change; storing is a later option |

## 17. Tradeoffs
- **Simplicity over scale:** synchronous everything, one process, no queue. Accepted: an LLM call blocks one request for several seconds.
- **Safety over convenience:** fail closed everywhere; any party change invalidates the check; on_hold blocks work on a case. Accepted: more partner approvals and some friction.
- **False positives over false negatives in matching:** the partner reviews more matches so fewer conflicts are missed.
- **Strict verification over usefulness:** paraphrased but correct AI text is flagged as unverified. Accepted: the lawyer may see fewer "green" segments.
- **No deletion in the MVP (A10):** simpler and audit-safe, but not acceptable for real data without a retention policy.
- **Code-level authorization before RLS:** faster to build and test; one missed filter is a real risk, covered by role-based tests (R6).

## 18. Rollout / Migration Notes
- **Environment:** local only (demo). Docker Compose with PostgreSQL; backend and frontend run locally. Schema migrations with Alembic from day one.
- **Seed data:** fictional people (including tricky Hebrew name variants for the G3 test set), three users (one per role), a few cases and documents.
- **Build order (each step is one Spec Kit feature; constitution v2.0.0, after the professor's final brief):**
  1. Foundation: project skeleton, DB, migrations, auth, users and roles, Access module, Audit module (W7, W9; I4, I5)
  2. Case Q&A Assistant: mock cases A-101 / B-202, case knowledge base with page/section passages and precedence, scope-filtered retrieval (RAG), the MCP tool `get_next_meeting`, public-sources knowledge base, answer verification, the seven acceptance tests (`specs/002-case-qa-assistant/`)
  - The earlier steps 2–7 (intake, conflict check, cases, documents, re-check, AI summary) are out of the MVP; their invariants are dormant (constitution v2.0.0).
- **Data migration:** none. There is no import from Drive in the MVP; existing data is entered by hand.
- **Feature flags:** the assistant is on only when `ANTHROPIC_API_KEY` is set in `.env` (`ASSISTANT_ENABLED` can turn it off).
- **Extension (A7):** added after step 7 as a separate Spec Kit feature, reading only through the Access and Cases modules.
- **Demo checklist:** a conflict on a name variant is caught → partner approves → case opens; a lawyer cannot open an unassigned case by URL; the audit view shows all of the above; an AI summary shows verified and flagged segments.
