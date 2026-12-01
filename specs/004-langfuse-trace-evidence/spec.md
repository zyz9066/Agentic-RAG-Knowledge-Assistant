# Feature Specification: Privacy-Preserving Langfuse Tracing and Successful-Run Evidence

**Feature Branch**: `004-langfuse-trace-evidence`

**Created**: 2026-11-29

**Status**: Draft

**Input**: User description: "Extend existing observability with authorized,
privacy-preserving question traces, truthful retrieval/task/generation metadata,
and independently confirmed successful-run evidence. Preserve existing answering
and consent behavior; provide offline verification and reproducible local setup."

## Clarifications

### Session 2026-11-29

- Q: How should the feature confirm that a successful question's trace arrived in Langfuse? → A: An explicitly authorized evaluator inspects the destination and records matching evidence; the application keeps its export status unconfirmed and performs no automatic or application-requested delivery inspection.
- Q: If a question worker crashes or is forcibly stopped, must its trace still show the final failure even when detailed step observations were lost? → A: Require a minimal request-correlated failure trace containing the safe failure category and available timing; mark lost observations and usage unavailable and export only under current authorization.
- Q: Should a previously authorized trace destination require fresh approval before receiving this feature's expanded metadata? → A: Yes. Require renewed approval after disclosure of the expanded fields; preserve existing local-confirmation lifetime and revocation rules and separate per-question evaluation-content confirmation.
- Q: If a tracing-approval update is interrupted, how should permissions recover? → A: Apply changes all-or-nothing; preserve previously valid grants, withhold uncommitted expanded approval, and permit existing scope only when its current authorization can be validated. Otherwise disable export, surface a safe warning, and keep answering usable.
- Q: When should request-specific tracing data be discarded, including records left by an abandoned browser session? → A: Release tracing-only private mappings, evaluation candidates/payload and per-request disclosure context after terminal finalization and the one-time export decision. Retain only content-free terminal trace/status and minimal no-replay state until result clearing/replacement, session disposal, process exit or 30 minutes without session activity, whichever occurs first. Preserve shared destination approval, existing answer retention and execution limits; disposal must not permit replay or resubmission.
- Q: Which activity should reset the 30-minute timer for retaining a session's sanitized tracing records? → A: Only explicit user interaction with the application, including submission, resets it. Start at request acceptance; routine polling, scheduled reruns and worker updates do not reset it. If the idle limit has already elapsed at terminal finalization, discard terminal tracing records immediately after the export decision.
- Q: Must qualifying successful-run evidence include every required workflow step and model call that actually ran? → A: Yes. Require the correlated root and all required executed steps/model calls, including retries/conversions, with correct nesting, timing, available metadata and retrieved/cited relationships. Lost required observations disqualify the successful-run deliverable; genuinely unavailable usage is allowed when identified truthfully, and skipped steps remain absent. Matching destination inspection can establish persistence without establishing full qualification.
- Q: Which rule should distinguish failed demonstrations from those that are still unverified? → A: Confirmed requires every applicable approval and qualifying answer, persistence, coverage and safe-retention criterion. Otherwise definitive observed answer or instrumentation failure, including known loss of required observations, means failed even when other evidence is missing. Otherwise missing or inconclusive prerequisites/evidence means unverified; an unmatched or temporarily absent trace alone is not failure.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Inspect an Authorized Question Workflow (Priority: P1)

As a user, I want useful question-workflow traces when I authorize tracing, so
that I can investigate retrieval, agent execution, generation, and failures
without unintentionally disclosing my questions or documents.

**Why this priority**: Existing traces omit useful execution relationships and
retrieval/generation metadata. Improving those observations must not weaken
privacy or change the answer.

**Independent Test**: Run a deterministic question workflow against an
authorized recording destination, inspect its observations and disclosure
boundaries, and repeat with tracing disabled, revoked, and failing. This
establishes instrumentation behavior without claiming real trace delivery.

**Acceptance Scenarios**:

1. **Given** indexed knowledge and an authorized destination, with no question
   content confirmation, **When** a user submits a question, **Then** exactly one
   correlated root trace represents the request, with executed retrieval, task,
   generation, freshness, and outcome observations; safe timing, status, model,
   usage, and opaque source references are present where applicable, and raw
   questions, document text, filenames, paths, and credentials are absent.
2. **Given** the exact bundled evaluation sources, a matching selected case,
   independently authorized destination, and separate confirmation of its
   disclosed question/source fields for this request, **When** the question runs,
   **Then** the trace contains the approved question and eligible retrieved and
   final cited source identifiers with their roles distinguished, without
   document text or unrelated source identifiers.
3. **Given** an indexed document with a familiar sample filename but unverified
   content or chunk provenance, **When** evaluation fields are prepared for
   export, **Then** its identifying fields are omitted, a safe eligibility
   diagnostic explains the limitation, and answering is unaffected.
4. **Given** disabled tracing or revoked permission, **When** a question runs,
   **Then** no unauthorized destination dispatch occurs, the answer remains
   usable, and disabled tracing is distinguishable from unavailable tracing;
   already delivered data is not described as recalled.
   A legacy grant without renewed approval does not authorize expanded metadata:
   show that renewed approval is required and withhold the expanded fields.
5. **Given** insufficient evidence, **When** the workflow abstains, **Then** its
   actual outcome is recorded, only entered steps and actual model calls appear,
   and a skipped verifier call does not appear as an executed generation.
6. **Given** a retrieval, model, task, or execution-limit failure, **When** failure
   handling completes, **Then** entered steps and a safe failure category are
   observable, existing failure-specific user guidance remains available, and
   sensitive exception details are excluded. If a crash or forced stop loses
   detailed observations, a minimal correlated terminal failure record remains
   available and explicitly marks the lost detail unavailable.
7. **Given** a valid answer and a failed trace export, **When** the result is
   displayed, **Then** the valid answer remains available, the trace problem is
   reported separately, and delivery is not labeled confirmed.
8. **Given** deterministic calls with known timing and usage, including a retry,
   **When** observations are inspected, **Then** execution relationships and
   timing match the actual calls, usage is counted once per call, and estimated,
   measured, and unavailable values are distinguished.

---

### User Story 2 - Verify a Successful Persisted Trace (Priority: P1)

As the assignment evaluator, I want reproducible evidence connecting a
successful cited application answer to its persisted Langfuse trace, so that I
can verify the real integration rather than rely on mocks or a successful flush.

**Why this priority**: The assignment explicitly requires successful-run trace
evidence. An implementation and passing offline tests do not establish that a
real destination received the corresponding question trace.

**Independent Test**: After separate live-run and disclosure approvals, submit
one answerable bundled case through the application, inspect its corresponding
trace at the destination, and retain a sanitized evidence artifact. This does
not require calculating the complete evaluation metrics or generating a report.

**Acceptance Scenarios**:

1. **Given** an explicitly approved local-model run, trace destination,
   destination inspection, and disclosed evaluation fields, **When** an
   answerable bundled case runs through the application, **Then** a supported
   answer with citations appears, its matching trace is independently found in
   Langfuse, and sanitized evidence records the actual trace identifier or URL,
   request correlation, complete required observation coverage, revision, time,
   and scope. Genuinely unavailable usage is identified, not fabricated; lost
   required observations do not qualify.
2. **Given** only an application operation ID, a queued export, or a successful
   flush, **When** the evaluator reviews evidence, **Then** delivery remains
   unconfirmed and successful persistence is not claimed.
3. **Given** an unavailable model or destination, absent authorization, a failed
   answer, or a trace that cannot be correlated, **When** demonstration readiness
   is assessed, **Then** definitive observed answer or instrumentation failure
   means failed even if other evidence is missing; otherwise missing or
   inconclusive prerequisites/evidence means unverified. Record safe blockers;
   no synthetic replacement is presented as live evidence.
4. **Given** destination-side evidence from a particular revision and request,
   **When** it is retained for submission, **Then** it is identified as evidence
   of that run only, not proof that later revisions or every question succeeded.
5. **Given** a cited answer and matching persisted trace but known loss of a
   required executed observation, **When** the evaluator classifies the run,
   **Then** the successful-run demonstration is failed, persistence may be
   recorded as an independently observed fact, and the application remains
   unconfirmed. Genuinely unavailable provider usage alone is not such a loss.

---

### User Story 3 - Reproduce Setup and Verify Offline (Priority: P2)

As a developer, I want deterministic offline tests and clear local Langfuse
instructions, so that I can verify instrumentation without live services and
reproduce the authorized demonstration when needed.

**Why this priority**: Repeatable setup and independent tests make the feature
maintainable and allow a clean evaluator environment to exercise it safely.

**Independent Test**: Follow the documented prerequisites and run the offline
checks without credentials or downloads. Separately, an authorized evaluator
follows the local setup and trace-inspection procedure.

**Acceptance Scenarios**:

1. **Given** a clean environment with supported prerequisites, **When** a
   developer follows setup instructions, **Then** they can configure and start
   the application and local Langfuse, understand required approvals, and locate
   the demonstrated trace without putting credentials in source control.
2. **Given** no model or observability service credentials, **When** deterministic
   checks run, **Then** trace relationships, timing, usage, metadata exclusions,
   consent, failure behavior, and evidence classification are verifiable without
   downloads or external calls.
3. **Given** no authorized tracing configuration, **When** the developer follows
   the documented no-tracing procedure, **Then** answering remains available and
   the visible tracing state matches the actual configuration.

---

### Edge Cases

- A request is rerun in the UI or another browser session submits concurrently:
  observations must retain their own request identity without resubmission or
  cross-request content/usage leakage.
- A browser session is abandoned or its result is cleared/replaced: apply the
  request tracing disposal boundaries in FR-002, including the 30-minute
  inactivity limit, without extending worker execution or replaying an export.
- A draft is empty, uncited, partially supported, or contradicted: record the
  actual answer classification and only generations that occurred.
- A structured-output conversion or retry makes additional model calls:
  account for each actual call once under the responsible task.
- A source is retrieved but never cited, cited by several claims, or replaced
  during inference: retain distinct retrieval/citation roles, recheck exceptional
  source eligibility at dispatch, and preserve existing answer freshness checks.
- An evaluation case retrieves sources outside that case's permitted knowledge:
  opaque references may describe retrieval, but exceptional identifying fields
  must not reveal those sources.
- A bundled source is unreadable, has the same name with different content, or
  no longer matches its ordered chunks: omit unverified identifying fields and
  surface the limitation without fabricating eligibility.
- Permission or routing changes after collection but before dispatch: current
  authorization governs dispatch; stale confirmation cannot authorize it.
- An existing grant predates the expanded metadata disclosure: withhold expanded
  fields until renewed approval, show the renewal requirement, and do not treat
  a UI rerun or evaluation-case selection as renewed destination approval.
- A worker times out, crashes, or is terminated: do not claim unfinished steps
  succeeded or reconstruct unavailable observations as measured events. Preserve
  a minimal correlated failure record with safe category and available timing,
  mark lost observations/usage unavailable, and honor current export permission.
- Model usage is absent, estimated, or cumulative across reused instances:
  distinguish absence from zero and avoid duplicate or inherited usage.
- Export happens after execution or clock precision cannot distinguish two
  boundaries: preserve measured execution timing/precision rather than claiming
  export time was execution time.
- The destination is eventually consistent, unavailable during inspection, or
  returns a trace with the wrong request ID: leave delivery unconfirmed until
  matching destination-side evidence is available.
- A screenshot exposes account details, other traces, secrets, or unrelated
  content: sanitize it before retention or do not retain it.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Extend existing question observability without introducing a
  parallel tracing system or changing upload, retrieval, citation, abstention,
  runtime ownership, bounded execution, or submission behavior.
- **FR-002**: Preserve content-free, non-persisted local question records when
  tracing is unavailable or unauthorized. Export only with the existing
  destination authorization or valid process-lifetime local confirmation.
  Expanded fields additionally require affirmative approval of the updated
  disclosure. Previously granted permission MUST NOT implicitly authorize
  expanded fields; show the renewal requirement and withhold those fields until
  approved. Already approved legacy fields MAY continue under existing permission
  if the limited export scope is accurately disclosed. Changes to stored
  disclosure approvals and their supporting permission state MUST be
  all-or-nothing. An interrupted or failed update MUST preserve the last valid
  grants without granting uncommitted expanded scope. Existing scope remains
  usable only when its current authorization can be validated; if validation
  is unavailable or fails, disable affected export. Surface a safe recovery
  warning separately without changing the answer workflow. Recovery MUST NOT
  infer consent or automatically upgrade a legacy grant.
  After terminal finalization and the one-time export decision, including
  disabled export, failure or cancellation, release tracing-only private source
  mappings, evaluation candidates/payload and per-request disclosure context.
  Retain only content-free terminal trace/status and minimal no-replay state
  while the existing result is current; discard them on result clearing or
  replacement, session disposal, process exit, or 30 minutes without session
  activity, whichever occurs first. This cleanup MUST NOT change shared
  destination approval or existing answer retention, or permit replay or
  resubmission. Abandoned in-flight jobs remain subject to existing execution
  limits and terminal failure handling. Measure inactivity from request
  acceptance or the latest explicit user interaction with the application;
  routine polling, scheduled reruns and worker updates MUST NOT reset it.
  If 30 idle minutes have already elapsed at terminal finalization, discard
  terminal tracing records immediately after the export decision.
- **FR-003**: Each exported question execution MUST have exactly one logical
  root trace correlated by an opaque request ID. UI reruns and concurrent
  requests MUST NOT create duplicate executions or associate another request's
  observations, content, or usage with that trace.
- **FR-004**: Observe retrieval, executed drafting and verification tasks, actual
  model calls, freshness checking, and terminal outcome. Preserve nesting between
  workflow, responsible task, and generation, with controlled agent/task role
  names. A skipped operation MUST NOT appear as an executed one.
- **FR-005**: Observations MUST distinguish success, failure, and actual terminal
  answer classification, including complete, partial, abstained, no knowledge,
  and failed outcomes. Entered failed steps MUST include a safe failure category;
  incomplete or unavailable observations MUST NOT imply completion. A worker
  crash, timeout termination, or forced stop MUST retain a minimal local terminal
  failure record for the same root/request identity with safe failure category
  and available timing, explicitly identifying lost observations/usage as
  unavailable. Export it only under current authorization, without creating a
  second logical root if partial observations were already exported.
- **FR-006**: Record actual execution start/end information and non-negative
  elapsed duration for the root and executed observations. Export time MUST NOT
  be presented as execution time. Declare timing precision and limitations when
  relevant; unavailable timing MUST NOT be fabricated.
- **FR-007**: Record sanitized model identity and per-call usage when available.
  Identify provider-reported values and estimates explicitly. Missing values
  MUST remain unavailable rather than zero, and retries or reused model objects
  MUST NOT cause duplicate or inherited usage in a request's totals.
- **FR-008**: Provide safe generation input/output metadata where available:
  message counts, input/output sizes with declared units, structured-output
  status, and claim counts where applicable. Do not automatically export raw
  prompts, model responses, questions, documents, or answers.
- **FR-009**: Record the retrieved context's ordering, available similarity
  scores, and opaque trace-local source references, including uncited retrievals.
  Distinguish retrieved and final cited sources and their relationships. Scores
  MUST NOT be represented as proof of relevance, sufficiency, or correctness.
- **FR-010**: Content-free source references MUST reveal no filename, path,
  actual document/chunk identifier, document text, vector, content fingerprint,
  or stable cross-request mapping. Repeated use of the same source in one trace
  MUST remain correlatable without exposing its underlying identity.
- **FR-011**: Retain the explicitly selected bundled-evaluation exception only
  with matching case selection, field-specific confirmation for that execution,
  and independent destination authorization. Disclose the question,
  destination, and permitted retrieved/cited source fields before confirmation;
  selection or confirmation MUST NOT grant permission for later requests.
- **FR-012**: In confirmed evaluation mode, distinguish eligible retrieved
  filename/chunk identifiers from final cited identifiers. Preserve existing
  selected-case source restrictions and full indexed-content/chunk provenance
  verification; a familiar filename alone MUST NOT authorize disclosure.
- **FR-013**: Recheck source eligibility, current authorization, and routing at
  dispatch under existing revocation guarantees. Omit unverified source fields;
  if request confirmation or destination permission is invalid, disclose no
  exceptional fields. Surface a safe diagnostic for requested content export
  that cannot proceed without changing the question outcome.
- **FR-014**: Exclude document text, secrets, unnecessary personal data,
  filesystem paths, persistent content fingerprints, vectors, raw exceptions,
  and unapproved question/answer content from exported traces, diagnostics,
  demonstration evidence, and supporting documentation. No automatic framework
  capture or alternative telemetry route may bypass these exclusions.
- **FR-015**: Keep disabled, unavailable, failed, unconfirmed, and confirmed
  tracing states distinguishable. Surface export problems separately and
  preserve a valid answer or the original application failure.
- **FR-016**: Preserve consent revocation and destination/routing-change
  behavior: no newly authorized dispatch under invalidated permission,
  outstanding unsent data handled under existing rules, and no claim that
  already delivered data has been recalled. Renewed approval for expanded fields
  MUST remain bound to the destination and disclosed scope; it does not extend
  local confirmation beyond the current process or grant per-question
  evaluation-content consent.
- **FR-017**: Queueing, successful flush, or an application operation ID MUST
  NOT establish delivery. Confirmation requires destination-side evidence
  identifying the matching trace and request, obtained by an explicitly
  authorized evaluator. The application MUST keep its export status unconfirmed
  after dispatch/flush and MUST NOT automatically inspect the destination or
  provide an application delivery-check action. The separate evidence artifact
  may record destination persistence as confirmed after matching evaluator
  inspection; without that evidence, state unconfirmed. Persistence confirmation
  alone MUST NOT qualify the full successful-run deliverable, which also
  requires the coverage and retained evidence in FR-019.
- **FR-018**: Provide a reproducible, separately authorized live demonstration
  using an answerable original bundled case through the existing application
  workflow, with an actual supported cited answer and its matching persisted
  Langfuse trace. A mock trace or abstention MUST NOT substitute for this
  successful-answer demonstration.
- **FR-019**: Retain at least one sanitized screenshot or exported trace summary,
  together with the actual Langfuse trace identifier or URL, opaque request
  correlation, case ID, observed answer status/citations, executed observation
  coverage, execution time, evaluated revision/working-tree identity, inspection
  time, verification scope, and limitations. Record only permitted fields.
  Successful-run qualification requires the correlated root, every executed
  retrieval, drafting, verification, freshness and terminal outcome step,
  and every actual model call, including retries and conversions, with correct
  nesting, timing, available metadata and retrieved/cited relationships.
  Lost required observations disqualify this deliverable even when persistence
  is confirmed. Genuinely unavailable provider usage does not disqualify it
  when identified truthfully; skipped steps remain absent. Minimal interrupted
  failure records satisfy FR-005, not this successful-run coverage requirement.
- **FR-020**: Live local-model calls, Langfuse inspection, destination export,
  exceptional content disclosure, and retention of contentful evidence MUST have
  their applicable explicit approvals. Specification, coding, test definitions,
  or content-free tracing consent alone MUST NOT authorize the demonstration.
- **FR-021**: If authorization, service availability, successful answering,
  request correlation, destination persistence, required observation coverage,
  or safe evidence retention cannot be established, record safe blockers and
  apply mutually exclusive evidence classifications in this order:
  `confirmed` only when every applicable approval and qualifying cited-answer,
  matching persisted trace, required observation coverage and safe-retention
  criterion is established; otherwise `failed` when definitive evidence shows
  a nonqualifying answer or instrumentation failure, including known loss of a
  required executed observation, even if other evidence is missing; otherwise
  `unverified` for missing or inconclusive prerequisites/evidence.
  An unmatched or temporarily absent trace alone is unverified, not proof of
  permanent nondelivery. Preserve observed failure causes separately from
  missing-evidence blockers, without retaining unapproved content.
  Do not declare this feature's live-evidence deliverable complete based only
  on offline tests or a confirmed persistence fact.
- **FR-022**: Provide deterministic offline tests of execution relationships,
  actual/skipped calls, retry usage, timing, source-role metadata, source
  eligibility, privacy exclusions, consent/revocation, failure isolation, and
  evidence confirmation/classification. They MUST require no credentials, live
  services, downloads, or external network access.
- **FR-023**: Document supported prerequisites, concrete local Langfuse setup
  and startup, application configuration, safe credential provision, required
  approvals, no-tracing operation, successful-run procedure, destination-side
  trace discovery, evidence sanitization, and troubleshooting. Explain how an
  evaluator correlates the answer and trace without using secrets in artifacts.
- **FR-024**: Preserve the existing five-case dataset and report skill. This
  feature MUST NOT generate the evaluation report, calculate unmeasured quality
  metrics, automatically invoke a skill, or broaden answer-model permissions.
- **FR-025**: During implementation, update directly affected earlier
  specifications/contracts and disclosures to reflect the narrowly scoped
  metadata extensions described below. Do not silently change the constitution,
  Feature 001 tracing exclusions, content consent, or source-eligibility rules.

### Compatibility and Scope Boundaries

Feature 002 FR-015/017 and its tracing contract currently limit ordinary
question traces to opaque operation IDs, controlled stages, status, elapsed
time, and model/usage fields; the contract excludes generic framework spans.
Feature 001's observability contract also has a restrictive field allowlist.

This feature explicitly extends the **question-workflow** allowlist with
controlled task/generation relationships, actual execution timing, safe
generation counts/status/size metadata, and opaque trace-local ranked
retrieval/citation references. Deliberate allowlisted observations are required,
not unrestricted automatic framework capture. Actual source identifiers and
question text remain prohibited in ordinary traces. Feature 001's own indexing
and standalone retrieval trace fields are unchanged.

The evaluation exception remains bounded by the existing selected case,
per-request field confirmation, verified sample content, and independently
authorized destination. Its scope expands from final cited sources to permitted
retrieved sources as well; it does not authorize other indexed documents or
standing content disclosure. A replacement that fails eligibility remains
excluded, not reclassified as safe by name.

Existing destination grants or local confirmations do not implicitly cover the
expanded metadata allowlist. Require renewed affirmative approval after the
updated disclosure; withhold expanded fields until then and identify the
limited/renewal-required state. Approved legacy fields may remain available
under their existing permission. Local confirmation still expires at process
end, and revocation/routing changes still invalidate affected permission.
Renewed metadata approval does not replace separate evaluation-field confirmation
for each request. This is an explicit consent-scope extension, not an automatic
upgrade of previously stored grants.

Destination-side inspection for successful-run evidence supplements the
existing acknowledgment requirement; local queueing/flush remains insufficient.
Inspection is an explicitly authorized evaluator procedure, not an automatic
or application-requested delivery check. Application export status remains
unconfirmed; confirmed delivery is recorded separately in the inspected
evidence artifact. An artifact's confirmation does not retroactively change
the application's export status.
The explicit non-durable cleanup rules do not create a durable or
destination-side trace-retention policy or blanket consent.

Out of scope: replacing UI/storage/model/workflow technology; arbitrary content
export; model downloads or automatic live checks; the complete evaluation
report/metrics; the separate Linux CI endpoint-authorization fix; unrelated
accessibility/performance work; final ZIP packaging and email submission.

### Key Entities *(include if feature involves data)*

- **Question trace**: One request-correlated workflow record containing its
  execution timing, terminal classification, and actually executed observations.
- **Execution observation**: An entered operation, task, or generation with a
  parent relationship, controlled role/name, timing, status, safe failure
  category, and applicable model/usage/input-output metadata.
- **Source reference**: A trace-local opaque reference with retrieval rank/score
  and citation role; verified identifying fields exist only under the confirmed
  evaluation exception.
- **Disclosure authorization**: Existing destination or local confirmation plus
  renewed approval of expanded metadata, independent per-request
  evaluation-field confirmation, and current eligibility. It distinguishes
  permission to export, inspect, and retain evidence.
- **Delivery evidence**: Destination-side observation of the actual trace
  identifier and matching request, with inspection scope/time; distinct from
  local dispatch or flush status.
- **Successful-run evidence artifact**: A sanitized screenshot or trace summary
  and supporting correlation, cited outcome, case, revision/time, coverage, and
  limitations for one authorized application demonstration.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Across deterministic complete, partial, abstained, no-knowledge,
  and failed cases, 100% of executed requests retain one root identity and the
  correct terminal classification, including a minimal failure record for worker
  crashes and forced stops; zero skipped calls appear as executed and zero lost
  observations are reconstructed as measurements.
- **SC-002**: Every actual generation in deterministic retry and reused-model
  cases is attributable to its responsible task and counted once; all supplied
  timing and usage match known observations at the declared precision, with
  zero unavailable values mislabeled as measured zeros.
- **SC-003**: Across unauthorized, revoked, and invalid-confirmation cases, zero
  unauthorized dispatches or exceptional fields are observed; a legacy grant
  without renewed approval exports zero expanded fields. Across
  content-free and confirmed-evaluation fixtures, zero prohibited fields or
  unverified identifying references appear in retained/exported payloads.
- **SC-004**: For every tested retrieved item, including uncited items, the
  trace preserves ordering and an opaque within-run relationship; all final
  cited references resolve to that run's retrieved context without exposing
  persistent source identity in content-free mode.
- **SC-005**: Every deterministic export-failure case preserves the original
  valid answer or application failure and shows a separate tracing diagnostic.
  No queue/flush-only or mismatched-destination fixture is classified as
  confirmed delivery. All deterministic evidence fixtures receive exactly one
  classification under FR-021; definitive observed failure remains failed when
  inspection, correlation or retention evidence is also missing.
- **SC-006**: At least one separately authorized live application execution
  produces a supported cited answer and matching destination-side trace, with
  the actual trace identifier/URL and sanitized supporting artifact retained.
  The trace includes every required executed observation and actual model call
  with the relationships and metadata required by FR-019; zero lost required
  observations are accepted as full successful-run evidence. Truthfully
  unavailable provider usage is permitted, and skipped steps remain absent.
  Missing prerequisites alone mean this criterion is unverified, not passed;
  persistence confirmation alone is insufficient.
- **SC-007**: An evaluator can reproduce setup and inspect the demonstrated
  answer-to-trace relationship using the documented procedure, without
  undocumented credential steps or disclosing credentials in artifacts.
- **SC-008**: All feature-specific deterministic checks run without credentials,
  model downloads, or external services; results and remaining live blockers
  are identified for the evaluated revision without claiming unmeasured quality.

## Assumptions

- Python, CrewAI, Langfuse, the existing local model, and Streamlit are
  assignment/project constraints, not choices made by this specification.
  Implementation APIs, storage changes, and exporter mechanisms belong in the
  subsequent plan.
- The feature extends existing observations and permissions. It introduces no
  new authentication service, public deployment, external model, judge, or
  automatic telemetry destination.
- The original bundled answerable cases are suitable for the demonstration.
  Their non-sensitive character does not replace permission to export or
  inspect them. Existing selected-case source restrictions remain in force.
- Safe generation size metadata uses declared units and no content hashes.
  Source references are stable only within one trace, not across users or runs.
- The root and observed steps can remain local and non-persisted when export is
  disabled. Retained demonstration evidence is a separate, explicitly approved
  supporting artifact, not automatic retention of every question.
- Local Langfuse availability, installation/startup privileges, credentials, and
  a manually prepared model are evaluator-controlled prerequisites. Their
  availability and any demonstration approvals are not assumed from this request.
- A positive destination-side inspection establishes delivery for that trace.
  It is performed by an authorized evaluator, not by the application.
  Temporary absence during inspection does not prove permanent non-delivery.
- Offline instrumentation completion and live-evidence completion are separate
  gates. No performance or answer-quality target is inferred from one demo.
- No application code, earlier contracts, credentials, live trace, or actual
  evaluation report is changed/generated during specification creation.
