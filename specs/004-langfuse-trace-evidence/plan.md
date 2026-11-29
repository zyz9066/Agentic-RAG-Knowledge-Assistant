# Implementation Plan: Privacy-Preserving Langfuse Tracing and Successful-Run Evidence

**Branch**: `004-langfuse-trace-evidence` | **Date**: 2026-11-29 | **Spec**: [spec.md](spec.md)

**Input**: The active specification, including all eight accepted clarifications.
This planning refresh incorporates the five most recent answers without
changing their requirements or reviewer-owned checklist markers.

## Summary

Extend the existing typed trace collector, permission manager, Langfuse sink,
owned question workers, local LLM adapter, evaluation verifier, and Streamlit
controls. Collect an execution tree locally; export only an explicitly
allowlisted projection after current destination/scope authorization.

Record model attempts at the actual Ollama chat-call boundary, not from
CrewAI's cumulative statistics. Transfer bounded, content-free observation
updates over the existing worker pipe so its owner can retain an interrupted
request's terminal trace. The application owner is the sole question exporter;
it holds the existing process-lifetime local confirmation and finalizes one
request/root identity.

Use the documented Langfuse OTLP endpoint inside the existing sink. Installed
OpenTelemetry APIs can serialize historical observation snapshots with exact
recorded timestamps and parent IDs; Langfuse 5.2.0's high-level start methods
cannot accept a historical start time. The native serializer also keeps actual
dispatch on the permission manager's controlled HTTP transport, rather than
assuming the SDK's REST HTTP client controls its separate OTLP transport.
This is an internal exporter replacement, not another collector or trace system.

Renewed metadata approval is mandatory before question export; no legacy-only
question-export mode is planned. Existing legacy permissions remain meaningful
for unchanged Feature 001 operations. Successful-run confirmation belongs only
in separately authorized evaluator evidence, never in the application's export
status.

Release tracing-only private context after terminal finalization/export
disposition. Keep content-free trace views only until the current result is
cleared/replaced, session disposal, process exit or 30 idle minutes. Only
explicit user callbacks reset that clock. A registry-owned maintenance path
handles deadlines and disposal without requiring browser polls; it neither
extends execution nor replays old requests. Evidence separately records
persistence and qualifying coverage, with definitive failure taking precedence
over missing evidence.

## Technical Context

**Language/Version**: Python `>=3.11,<3.14`; Windows and Linux CI cover 3.11,
3.12, and 3.13. Read-only API probes used the project Python 3.13.18 environment.

**Primary Dependencies**: Preserve CrewAI 1.15.45, Langfuse 5.2.0,
Streamlit 1.67.0, Starlette 1.10.0, Uvicorn 0.54.0, FastEmbed 0.9.1,
and pypdf 7.1.1. Historical serialization uses already locked
`opentelemetry-sdk==1.45.2` and
`opentelemetry-exporter-otlp-proto-http==1.45.2`; declare these exact existing
versions as direct dependencies during implementation because app code will
import their public APIs. No package upgrade is required. Local self-hosted
Langfuse must be v4.59.0 or later, independently pinned for the demonstration.

**Storage**: Existing SQLite knowledge/permission database and local model
cache. Add destination-bound disclosure-version metadata to existing permission
storage. Trace trees, source mappings, worker snapshots, and question content
remain process-local, non-durable. Approved evidence is a separate manually
retained artifact, not automatic question storage.
Use additive, all-or-nothing permission-schema and approval transactions;
preserve validated prior grants after failure and never infer expanded consent.
Retained interactive answers keep their existing lifecycle, but do not own
copies of expirable trace trees, exceptional payloads or tracing warnings.

**Testing**: Existing pytest fakes and network guard, in-memory OTLP
serialization/recording transport, Streamlit AppTest, Ruff, Pyright, and locked
Windows/Linux CI. Live models, services, and evidence remain opt-in.

**Target Platform**: Local loopback-only application on Windows/Linux.
Langfuse uses a separately operated Docker Compose installation; Docker Desktop
and a POSIX shell are needed for the official Windows setup procedure.

**Project Type**: Existing modular Python monolith with Streamlit UI and owned,
spawned question workers; not a new public API or distributed queue.

**Performance Goals**: Preserve current execution bounds: one active request
per application session, 300-second worker timeout, 120-second agent execution
limit, existing call/context/output limits. No new latency target is claimed.
Use bounded IPC envelopes and a single bounded terminal export; no model or
destination work in progress reporting and no delivery polling.
Trace retention is bounded by 1,800 seconds of monotonic inactivity measured
from acceptance/latest explicit user interaction. Maintenance uses bounded
waits and does not treat worker updates or scheduled reruns as activity.

**Constraints**: No automatic content capture, new telemetry route, downloads,
live-service checks, or standing evaluation-content grants. Export failures must
not replace answers. No confirmed application delivery state. Planning grants
no installation, startup, model, inspection, disclosure, or retention permission.

**Scale/Scope**: Local application and existing five-case evaluation corpus;
three user stories, 25 functional requirements, and eight success criteria.
No change to corpus contents, report skill, provider, UI framework, vector
store, assignment metrics, or submission packaging.

## Constitution Check

*Gate evaluated before Phase 0 research and again after Phase 1 design.*

| Principle/constraint | Pre-research gate | Post-design assessment |
|---|---|---|
| Evidence and provenance | PASS: preserve retrieval, citations, freshness and abstention | PASS: trace references never become answer evidence; exact evaluation provenance checked again at dispatch |
| Security and privacy | PASS: consent and exclusions constrain all research/design | PASS: allowlisted trees, atomic approval recovery, private-context disposal, bounded retention, safe IPC and controlled transport |
| Modular Python architecture | PASS: existing boundaries are the integration points | PASS: collector/sink stay in observability; runtime/registry remain owned; no new service or orchestration |
| Verifiable quality | PASS: deterministic tests are required, live evidence separately gated | PASS: measurable fixtures cover tree/timing/usage/authorization; real delivery remains unverified |
| Observable reliability | PASS: timing and lost-detail truthfulness are required | PASS: recorded timestamps, per-attempt usage, owner fallback, independent answer/export outcomes |
| Technical/workflow constraints | PASS: retain Python matrix and pinned stack | PASS: same-version direct OTel declarations only; focused changes, typed interfaces, documentation and CI gates |

No constitution amendment or exception is needed. These are design-compliance
gates, not claims that unimplemented tests or a live demonstration have passed.

## Project Structure

### Documentation (this feature)

```text
specs/004-langfuse-trace-evidence/
  spec.md
  plan.md
  research.md
  data-model.md
  quickstart.md
  checklists/requirements.md
  checklists/trace-readiness.md
  contracts/
    trace-export.md
    question-worker.md
    successful-run-evidence.md
  tasks.md                # existing downstream artifact; regenerate after this refresh
```

An earlier task list exists, but its canonical-field citations and verification
details must be refreshed by `/speckit-tasks`. This command does not edit tasks
or mark either checklist complete. No successful-run evidence has been generated.

### Source Code (repository root)

```text
app/
  observability.py       # typed tree, scope permission, sanitizer, existing sink
  local_model.py         # actual chat-attempt metadata and per-response usage
  question_workflow.py   # responsible task/agent scopes; unchanged RAG behavior
  question_jobs.py       # bounded pipe updates, owner finalization and fallback
  server.py              # registry maintenance lifetime/shutdown only
  evaluation.py          # full source/chunk verification and safe projections
  ui.py                  # renewed disclosure; owner permission integration
  config.py              # existing environment configuration
  storage.py             # existing knowledge snapshots and revision invariants
tests/
  conftest.py
  unit/
    test_observability.py
    test_question_observability.py
    test_local_model.py
    test_question_workflow.py
    test_question_jobs.py
    test_server.py
    test_feature_002_evaluation.py
  integration/
    test_trace_permission.py
    test_question_ui.py
    test_question_storage.py
    test_upload_ui.py
    test_live_question_trace.py
README.md
.env.example
pyproject.toml
uv.lock
.github/workflows/ci.yml
evaluation/feature_002/
```

**Structure Decision**: Keep implementation in existing modules. An optional
small native-serialization helper may be extracted within observability only
if needed for clarity; no parallel tracing package, persistent trace database,
new queue service, or general-purpose telemetry abstraction.

## Phase 0: Resolved Research

[research.md](research.md) records installed API receipts, official sources,
decisions and rejected alternatives. Historical timestamp/nesting serialization
was verified locally without constructing a network client. The latest accepted
policies are incorporated in the lifecycle, recovery and evidence decisions.
Installed Streamlit callback/lifespan references and official SQLite transaction
documentation inform this refresh. Implementation, CI and destination
persistence remain future verification gates, not research assumptions.

## Phase 1: Design and Integration

1. Extend `TraceRecord`/`TraceStep` and their sanitizer with question-only typed
   identity, hierarchy, timing, generation and source-role fields. Keep old
   indexing/standalone retrieval allowlists and public behavior intact.
2. Enter controlled drafting/verifying task scopes around the existing Crew
   executions. Nested actual HTTP chat attempts inherit that scope, including
   converter/retry calls without `from_task`. Keep skipped verifier calls absent.
   Deterministic verification filtering may be observed without inventing an
   agent or generation.
3. Preserve provider counts from each response before output validation can
   fail. Missing/invalid counts are unavailable, not defaulted to zero. Do not
   copy cumulative Crew totals or last-call usage to parent accounting.
4. Assign opaque references to all retrieved chunks; keep identity/version
   mappings private and discard them with the request. Apply freshness before
   final citation-role assignment. Independently verify any evaluation identifier
   against its retrieval stamp and the full current bundled-document chunks.
5. Add disclosure-version approval without auto-migrating legacy grants.
   Use the existing explicit `BEGIN IMMEDIATE`/commit/rollback pattern for
   additive schema and multi-row approval updates; execute DDL statements
   individually, not through an implicitly committing `executescript`.
   Validate retained grants against current routing/scope after recovery.
   Surface safe failures and disable affected export if validation is unavailable.
6. Reuse cached UI permission ownership and the process-wide registry.
   Record explicit widget activity through callbacks, not full-run detection.
   Maintain worker deadlines and trace expiry in one owner maintenance path;
   manage its close/join through the existing ASGI lifecycle and process-exit
   fallback. No Streamlit state access from maintenance threads.
   Clear private mappings/candidates/consent and owner permission/verifier
   references in terminal cleanup, including disabled/failed export.
   UI session state retains answers and opaque lookup identity, not trace
   snapshots; retrieve a short-lived trace view from the owner when rendering.
   Expire before accepting a late activity update so expired records cannot
   revive. Direct evaluation callers use the same in-process owner/disposal
   boundary, not a bypass or a second exporter.
7. Serialize only the authorized projection with recorded timestamps and fixed
   IDs, using documented Langfuse mappings. Handle HTTP rejection, partial
   ingestion responses, timeout and encoding failure as separate trace warnings.
   Neither acceptance nor flush establishes persistence.
8. Update disclosures and setup documentation; define the manual evidence
   procedure and pure typed evidence validator. Record persistence independently
   from complete required observation coverage. Confirm the demonstration only
   when all approvals, cited outcome, matching persistence, qualifying coverage
   and safe retention are established; otherwise definitive failure precedes
   missing/inconclusive evidence. Do not add an application inspection button,
   polling endpoint, automatic evidence generator, or report invocation.

Details and invariants are in [data-model.md](data-model.md),
[trace export](contracts/trace-export.md), [worker communication](contracts/question-worker.md),
and [evidence](contracts/successful-run-evidence.md).

### Directly affected earlier artifacts

Implementation must update Feature 002 [specification](../002-grounded-question-answering/spec.md)
FR-015/017 and its [question-workflow contract](../002-grounded-question-answering/contracts/question-workflow.md):
narrow question metadata extension, explicit observations instead of generic
framework spans, renewed approval, eligible retrieved versus cited identifiers,
owner finalization, and evaluator-only confirmation.
Update its evaluation disclosure/contract references wherever they describe
the previous cited-only exception. Update README and `.env.example` guidance,
not real credential values.

Feature 001's [knowledge-workflow contract](../001-knowledge-upload-indexing/contracts/knowledge-workflow.md)
retains its own field allowlist and consent behavior. Shared permission schema
documentation may cross-reference scope versioning; do not broaden indexing
or standalone retrieval fields. Earlier artifacts are identified here but
are not edited by this planning command.

### Verification gates for implementation

| Coverage | Required measurable check |
|---|---|
| FR-001, 003-006 / SC-001 | All five terminal classifications plus crash/timeout/cancel retain one root; zero invented or skipped calls |
| FR-006-008 / SC-002 | Deterministic timestamps survive decoded OTLP exactly; retries and reused models count once; missing counts are absent, measured zeros retained |
| FR-002, 010-014, 016 / SC-003 | No unauthorized transport/implicit upgrades; atomic interrupted recovery preserves validated prior grants; private context released after every terminal disposition; zero expired trace views at 1,800 idle seconds and no reset by polling |
| FR-009, 012 / SC-004 | Every retrieved chunk has rank/ref; final citations resolve to retrieved refs; uncited/changed/multi-claim sources distinguished |
| FR-015, 017, 021 / SC-005 | Export error preserves answer/original failure; exactly one evidence classification; observed failure plus missing inspection remains failed; unmatched/absent trace alone remains unverified |
| FR-018-021 / SC-006 | All approvals, cited answer, matching inspected persistence and safe retention; every required executed observation present with valid nesting/timing/source roles; lost required detail fails qualification, genuinely unavailable usage alone does not |
| FR-023 / SC-007 | Documented independent local deployment, safe configuration, authorization, inspection and no-tracing procedure |
| FR-022, 024-025 / SC-008 | Offline fixtures, exact localhost endpoint registration, focused UI/integration checks, locked matrix, aligned earlier contracts; corpus/report unchanged |

Start with the related unit/integration selectors in [quickstart.md](quickstart.md).
Escalate to existing offline suite and all six CI matrix jobs before completion.
Do not weaken the socket guard, claim remote CI passed without results, or repair
unrelated CI/accessibility/performance issues.
Required checks that are pending, failed or unavailable block a
feature-complete claim, even when local checks or the live demonstration pass.
Record offline-complete, live-evidence status and CI status separately; approval
to publish or start CI is not implied by planning.

Focused lifecycle cases must exercise 1,799 versus 1,800 idle seconds, user
activity before expiry, late activity after expiry, automatic polling,
abandonment with no UI polling, cancelled/failed/disabled export cleanup,
shared approvals and answer retention, shutdown and no replay. Use injected
clocks/maintenance drivers rather than 30-minute sleeps or live services.
Reassess the custom readiness checklist after downstream alignment; its four
open markers are not automatically approved by this planning refresh.

## Complexity Tracking

No constitution violations. The only necessary exporter deviation is native
historical OTLP serialization inside the existing sink; public SDK start
methods lack a historical start parameter and a default SDK exporter does not
inherit the existing guarded HTTP transport. No extra application service is
introduced.
