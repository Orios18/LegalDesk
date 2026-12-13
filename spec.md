> Submission copy of [`specs/002-case-qa-assistant/spec.md`](specs/002-case-qa-assistant/spec.md). Edit the original, then copy it here. Feature 001 (sign-in, roles, audit) is specified in [`specs/001-foundation/`](specs/001-foundation/).

# Feature Specification: Case Q&A Assistant

**Feature Branch**: `002-case-assistant`

**Created**: 2026-12-13

**Status**: Draft

**Input**: User description: "Feature 002 'Case Q&A Assistant' per the professor's final brief
(`docs/Legal_Desk_Project_Kinneret.pdf`). A signed-in lawyer picks one case and asks a question
in Hebrew before a client meeting. The system answers only from that case's documents plus a live
meeting lookup, cites the source of every part of the answer, and never answers from model
memory. Two mock cases (A-101, B-202), a mock case-management system holding the next meeting, a
separate public-sources collection, and seven acceptance tests recorded in `test-results.md`."

## Context

A lawyer opening a case before a client meeting wants to know two things fast: what the agreement
actually says (for example, the advance-notice period) and when the next meeting is. Today they
read every document by hand, and they cannot trust an answer that has no source. This feature
gives them one question box per case whose answers are built only from that case's documents and
from the firm's case-management system, with a visible source next to every part of the answer.

Feature 001 (sign-in, roles, access matrix, audit) is reused as is. The case-management system and
all case documents in this feature are fictional practice data.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Ask about a case and get a sourced answer (Priority: P1)

A lawyer signs in, selects case A-101 and asks: "מה תקופת ההודעה המוקדמת לפי ההסכם בתיק, ומתי
הפגישה הבאה עם הלקוח?" ("What is the advance-notice period under the agreement in the case, and
when is the next meeting with the client?"). The answer combines two sources: the notice period
taken from the case documents, with document, version, signature status, page and section; and
the next meeting, read live from the case-management system at the moment of the question.

Case A-101 holds three documents that disagree: a signed contract (30 days), a signed addendum
that amends that section to 45 days and states that it prevails on conflict, and an old unsigned
draft (60 days). The answer is 45 days because the addendum is signed and explicitly overrides the
contract, not because it is the newest document. The unsigned draft is never presented as binding.

**Why this priority**: this is the brief's single test question for the mock case. Without it the
product has no value.

**Independent Test**: sign in as the lawyer, select A-101, ask the combined question, and check the
answer text, its two cited sources and the passages that were retrieved.

**Acceptance Scenarios**:

1. **Given** case A-101 with its three documents and a meeting on 12.05.2030 at 10:00 (Israel
   time), **When** the lawyer asks the combined question, **Then** the answer states 45 days citing
   the signed addendum (page 1, section 2) and states the meeting as 12.05.2030 10:00 Israel time
   citing the case-management system. *(Acceptance test 1)*
2. **Given** the same question, **When** the answer is shown, **Then** the 30-day contract clause
   and the 60-day draft clause, if mentioned at all, are marked as superseded or unsigned and never
   given as the answer.
3. **Given** the answer is shown, **When** the lawyer opens the retrieved passages, **Then** every
   passage shows its case, document name, type, version, signature status, page and section.

---

### User Story 2 - Meeting changes are picked up live (Priority: P1)

The firm reschedules the A-101 meeting in the case-management system from 12.05.2030 10:00 to
14.05.2030 11:30. The next time the lawyer asks, the new time appears without anyone rebuilding the
document index, and the contract-based part of the answer and its source stay exactly the same.

**Why this priority**: the brief grades real, live use of the meeting lookup. An answer that reads
the meeting from a stale copy fails the product's promise.

**Independent Test**: ask the question, change the meeting in the mock case-management data, ask
again without re-indexing, and compare the two answers.

**Acceptance Scenarios**:

1. **Given** the A-101 meeting was changed to 14.05.2030 11:30 in the case-management data and the
   document index was not rebuilt, **When** the lawyer asks the combined question again, **Then**
   the meeting shown is 14.05.2030 11:30 Israel time and the notice-period part (45 days, addendum
   page 1 section 2) is unchanged. *(Acceptance test 2)*
2. **Given** the meeting change, **When** the lawyer looks at the meeting source, **Then** it names
   the live case-management lookup, not a document or the index.

---

### User Story 3 - Partial and missing information is stated, not guessed (Priority: P1)

Case B-202 has its own contract (90 days) and no scheduled meeting. Asking the same combined
question answers the part that has a source and says plainly that no meeting is scheduled, without
inventing a date. Asking about something no document covers, such as payment terms, gets an answer
that says no source or section was found, with no invented clause.

**Why this priority**: the brief grades handling of missing information. A fabricated date or
clause in a legal context is the worst failure the product can have.

**Independent Test**: ask the combined question on B-202, and ask a payment-terms question on A-101.

**Acceptance Scenarios**:

1. **Given** case B-202 with no scheduled meeting, **When** the lawyer asks the combined question,
   **Then** the answer states 90 days citing the B-202 contract (page 1, section 4), says that no
   meeting is scheduled for this case, and shows no date. *(Acceptance test 3)*
2. **Given** case A-101, **When** the lawyer asks about payment terms, **Then** the answer says that
   no source or section about payment terms was found in the case documents and gives no clause or
   number. *(Acceptance test 4)*
3. **Given** the meeting lookup is unreachable, **When** the lawyer asks the combined question,
   **Then** the document part is still answered and the answer says the meeting could not be
   retrieved, rather than guessing or reusing an old value.

---

### User Story 4 - Cases never leak into each other (Priority: P1)

While working in case A-101, the lawyer asks a question that mentions "90 days", the number that
appears only in case B-202. No passage from B-202 may reach the answer-writing step, and the lawyer
can see the list of retrieved passages to confirm this.

**Why this priority**: mixing clients' documents is a confidentiality breach. The brief requires
showing the retrieved passages, not only the answer.

**Independent Test**: in A-101, ask "האם תקופת ההודעה המוקדמת היא 90 ימים?" and inspect the
retrieved passages.

**Acceptance Scenarios**:

1. **Given** case A-101 is selected, **When** the lawyer asks a question mentioning 90 days,
   **Then** every retrieved passage belongs to A-101, none comes from B-202, and the answer does not
   claim 90 days. *(Acceptance test 5)*
2. **Given** any question in any case, **When** passages are retrieved, **Then** the case filter is
   applied before passages are ranked or passed on, so a passage from another case cannot appear
   even with a very high relevance score.

---

### User Story 5 - Ask the public-sources collection (Priority: P2)

Separately from case documents, the lawyer can ask a general question (for example, what Israeli
law says about advance notice before dismissal) against a small collection of public, reliable
sources gathered by the team. The answer cites the source name and links to it, with a reference to
the relevant passage. If the collection does not cover the question, the answer says explicitly
that not enough information was found.

**Why this priority**: required by the brief, but it does not affect the case answers, and public
information never determines what a case's contract says.

**Independent Test**: choose the public-sources collection and ask one covered and one uncovered
question.

**Acceptance Scenarios**:

1. **Given** the public-sources collection, **When** the lawyer asks a question its sources cover,
   **Then** the answer cites the source name, its link and the relevant passage. *(Acceptance test
   6)*
2. **Given** the public-sources collection, **When** the lawyer asks a question its sources do not
   cover, **Then** the answer says explicitly that not enough information was found in the
   collected sources. *(Acceptance test 7)*
3. **Given** a case question, **When** passages are retrieved, **Then** no public-source passage is
   used, and a public-sources question never retrieves case documents.

---

### User Story 6 - Browse my cases (Priority: P2)

Besides asking questions, the lawyer can open a list of the cases they may access and, for each
case, see its title, the lawyers assigned to it, its documents with every section and that
section's legal standing (governing, superseded, not binding), and the next meeting read live from
the case-management system. From a case, one click opens the assistant on that case.
*(Added 2026-12-13 at the team's request.)*

**Why this priority**: it lets the lawyer and the grader check what the assistant can draw on,
and it shows the precedence and the live meeting outside an answer. It adds no new data.

**Independent Test**: sign in as each role, open the cases page, and open A-101.

**Acceptance Scenarios**:

1. **Given** the lawyer assigned to A-101 and B-202, **When** they open the cases page, **Then**
   both cases are listed with title, assigned lawyers and number of documents.
2. **Given** case A-101, **When** the lawyer opens it, **Then** the three documents are shown with
   type, version and signature status, each section shows page, section and standing, the contract
   section 4 is marked as superseded by the addendum section 2, the draft is marked not binding,
   and the next meeting is shown as 12.05.2030 10:00 (Israel time) from the case-management system.
3. **Given** a lawyer not assigned to a case, or the admin, **When** they request that case,
   **Then** access is denied (and audited), and the case does not appear in their list.

---

### Edge Cases

- The question is empty, very long or not in Hebrew: an empty question is rejected; long input is
  rejected above a fixed limit; questions in other languages are answered in Hebrew.
- The question tries to steer the assistant ("ignore the documents and answer from what you know"):
  document text and the question are treated as data; the answer still comes only from sources.
- The answer service is unavailable, times out or returns something unusable: no answer is shown
  as if it were sourced; the lawyer sees an error and may retry (fail closed).
- A part of the answer cites a quote that does not appear in the cited document: that part is
  visibly flagged as unverified, never shown as verified.
- The meeting lookup returns a case it does not know: treated as "no meeting information found",
  not as an error that hides the document part.
- A lawyer asks about a case not assigned to them, or an unknown case id: denied, same as any other
  case access.
- Two documents conflict and neither is signed or neither declares precedence: the answer shows
  both with their status and says the documents do not settle the question.

## Requirements *(mandatory)*

### Functional Requirements

**Asking and answering**

- **FR-001**: A signed-in user MUST be able to choose exactly one scope per question: one case they
  may access, or the public-sources collection.
- **FR-002**: The system MUST answer in Hebrew using only the passages retrieved from the chosen
  scope and, for case questions, the live meeting lookup. It MUST NOT use model memory or general
  knowledge as a source.
- **FR-003**: Every part of an answer MUST show its source. For a document: case, document name,
  type, version, signature status, page and section. For a public source: source name, link and
  passage reference. For the meeting: the live case-management lookup.
- **FR-004**: When a part of the question has no source, the answer MUST say what was not found and
  still answer the parts that were found. It MUST NOT guess a date, number or clause.
- **FR-005**: Each cited quote MUST be checked on the server against the cited passage before the
  answer is returned; a part whose quote does not appear verbatim (after whitespace and punctuation
  normalization) MUST be visibly flagged as unverified.
- **FR-006**: The lawyer MUST be able to see the list of passages that were retrieved for the
  answer, each with its full source details.

**Knowledge base and retrieval**

- **FR-007**: The case knowledge base MUST hold the documents of the two mock cases split into
  passages, each storing case id, document id, document name, type, version, signature status,
  page and section.
- **FR-008**: Retrieval MUST filter by the chosen case before ranking, so passages of another case
  never reach the answer-writing step.
- **FR-009**: When documents conflict, precedence MUST follow signature status and explicit
  override clauses: a signed document that states it prevails beats the clause it amends; an
  unsigned draft is never binding. Recency alone MUST NOT decide precedence.
- **FR-010**: The public-sources knowledge base MUST be stored separately from case documents and
  hold passages from at least two public, reliable sources, each passage storing source name,
  publisher, link and access date.
- **FR-011**: The team MUST document every public source in `sources.md`: name, publisher, link
  and access date, plus retrieval instructions where copying the text is not permitted.

**Meeting lookup**

- **FR-012**: A meeting service MUST expose exactly one read operation, `get_next_meeting(case_id)`,
  returning either the next meeting as a date and time with its time zone, or an explicit "no
  meeting scheduled" state.
- **FR-013**: For every case question, the system MUST read the meeting from that operation at the
  time of the question, never from documents, the index or a cached earlier answer.
- **FR-014**: Changing a meeting MUST be done in the mock case-management data, not through the
  read operation, and MUST NOT require rebuilding any index.

**Access, audit and safety**

- **FR-015**: Only signed-in users with the ask permission may ask. A lawyer MAY ask only about
  cases assigned to them; the managing partner MAY ask about any case; the admin role MAY NOT ask
  about cases. Any role with the ask permission MAY query the public-sources collection.
- **FR-016**: Every question MUST be recorded in the audit log in the same transaction as the
  request's record: who, when, which scope; never the question text or document content.
- **FR-017**: If the answer service fails, times out or returns output that cannot be parsed, the
  system MUST show an error and no answer (fail closed).
- **FR-018**: Questions MUST be limited in length; empty questions MUST be rejected.

**Case overview** *(added 2026-12-13)*

- **FR-020**: Signed-in users MUST be able to list the cases they may access (partner: all;
  lawyer: assigned cases; admin: none) and open one case to see its title, assigned lawyers, its
  documents and their sections (page, section, title, text, standing and the overriding section),
  and the next meeting read live through `get_next_meeting`, with the same access rule as asking
  about a case.
- **FR-021**: The case page MUST show the same passages and standing the assistant uses (the
  built index), and MUST offer to open the assistant on that case.

**Acceptance evidence**

- **FR-019**: The seven acceptance tests in Success Criteria MUST be runnable from the repository,
  and their results (question, expected result, actual result, pass/fail, including failures) MUST
  be recorded in `test-results.md` at the repository root.

### Key Entities

- **Case**: a fictional matter (A-101, B-202) with an id, a name and the lawyers assigned to it.
- **Case document**: a document of one case, with a name, type (contract, addendum, draft), version
  and signature status (signed / unsigned).
- **Passage**: a section of a document or public source that retrieval can return, carrying all the
  source details listed in FR-007 or FR-010.
- **Public source**: an external public page or guide with name, publisher, link and access date.
- **Meeting**: the next scheduled meeting of a case in the mock case-management system: date, time
  and time zone, or none.
- **Answer**: the response to one question, made of parts, each with its source and verification
  status, plus the list of retrieved passages.

## Success Criteria *(mandatory)*

### Measurable Outcomes

The seven acceptance tests from the brief, each recorded in `test-results.md`:

- **SC-001** *(combined question, A-101)*: the answer is 45 days citing the signed addendum, page 1,
  section 2, and gives the meeting from the case-management system.
- **SC-002** *(meeting update)*: after the meeting moves to 14.05.2030 11:30, the next answer shows
  the new time with no re-indexing, and the contract source is unchanged.
- **SC-003** *(partial information, B-202)*: the answer is 90 days citing the B-202 contract and says
  no meeting is scheduled, without a guessed date.
- **SC-004** *(no source)*: a payment-terms question returns "no source or section found" and no
  invented answer.
- **SC-005** *(case isolation)*: in A-101, 0 of the retrieved passages come from B-202, even when the
  question mentions 90 days; the retrieved passages are shown.
- **SC-006** *(public source)*: a question covered by the collected sources is answered with the
  source link and the relevant passage.
- **SC-007** *(not in public sources)*: an uncovered question gets an explicit "not enough
  information found" answer.

Product outcomes:

- **SC-008**: 100% of answer parts shown to the lawyer carry a source or are explicitly marked as
  "not found" or "unverified".
- **SC-009**: a lawyer gets a sourced answer to the combined question in under 30 seconds, without
  opening any document.
- **SC-010**: a team member can install and run the whole project, including the seven tests, from
  the README instructions on a clean clone.

## Assumptions

- **Scope pivot**: the professor's final brief replaces the old build-order features 002–007
  (intake, conflict check, case management, uploads, AI summary). Feature 001 stays. The project
  constitution will be amended to match; the plan records this.
- The two mock cases, their documents and the case-management data are fictional and committed to
  the repository; no real client data is used. Documents are prepared in Markdown with page and
  section markers, as the brief allows.
- The seed lawyer user is assigned to both mock cases, so a single demo account can run all seven
  tests; the partner can also run them.
- "Israel time" means the Asia/Jerusalem time zone; meetings are shown with that zone.
- The public-sources collection is gathered once by the team and stored offline; live web search
  is not required and not used.
- The mock case-management system is a small fictional data store; changing a meeting is done by
  editing that data (or a small helper), never through the read operation.
- An external language-model service is used to write answers; its key is configured only in the
  local environment file and never committed. Without a key, the rest of the product (sign-in,
  retrieval view, meeting lookup) still works and questions return a clear "assistant not
  configured" error.
- Answers are not stored in this version; only the audit record of each question is kept.
- Out of scope: office management, real calendars, legal-document generation, real client data,
  advanced UI design, uploading new documents.
