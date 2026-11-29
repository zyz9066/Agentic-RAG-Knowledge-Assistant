---
description: "Executable implementation tasks for privacy-preserving Langfuse tracing"
---

# Tasks: Privacy-Preserving Langfuse Tracing and Successful-Run Evidence

**Input**: Design documents from `specs/004-langfuse-trace-evidence/`
**Prerequisites**: [plan.md](plan.md), [spec.md](spec.md), [research.md](research.md), [data-model.md](data-model.md), [contracts/](contracts/)

**Tests**: FR-022 requires deterministic offline tests. Live model, service, destination, inspection, disclosure, and evidence-retention actions remain separately authorized.

**Organization**: Tasks are grouped by user story so each phase has an independently testable implementation increment.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Prepare dependencies and verification inputs.

- [ ] T001 Declare `opentelemetry-sdk==1.45.2` and `opentelemetry-exporter-otlp-proto-http==1.45.2` as direct dependencies in `pyproject.toml` and refresh `uv.lock`.
- [ ] T002 Confirm the implementation baselines and affected symbols in `app/observability.py`, `app/question_jobs.py`, `app/local_model.py`, `app/question_workflow.py`, `app/evaluation.py`, `app/ui.py`, and `app/storage.py`.
- [ ] T003 Review `specs/004-langfuse-trace-evidence/checklists/trace-readiness.md` as reviewer-owned; do not change checklist markers or infer authorization from this task generation.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Establish typed trace, permission, source, worker, and evidence contracts used by every user story.

**CRITICAL**: No user-story implementation begins until these shared contracts are complete.

- [ ] T004 [P] Add immutable trace-contract fixtures and invalid-tree/privacy sentinel tests in `tests/unit/test_observability.py`.
- [ ] T005 [P] Add atomic permission, legacy renewal, route/revocation, and unavailable-validation tests in `tests/integration/test_trace_permission.py`.
- [ ] T006 [P] Add bounded worker-envelope, duplicate/stale update, crash, timeout, and cleanup fixtures in `tests/unit/test_question_jobs.py`.
- [ ] T007 Extend `TraceRecord`, `TraceStep`, `Timing`, `GenerationMetadata`, `UsageDetails`, `UsageValue`, and `SourceReference` in `app/observability.py` from [data-model.md](data-model.md#canonical-field-identifiers); implement `TraceRecord.operation_id`, `TraceRecord.trace_id`, `TraceRecord.root_observation_id`, `TraceRecord.name`, `TraceRecord.status`, `TraceRecord.outcome`, `TraceRecord.failure_category`, `TraceRecord.timing`, `TraceRecord.steps`, `TraceRecord.sources`, `TraceRecord.detail_state`, `TraceRecord.evaluation_payload`, and `TraceRecord.export_status`; `TraceStep.operation_id`, `TraceStep.observation_id`, `TraceStep.parent_id`, `TraceStep.name`, `TraceStep.observation_type`, `TraceStep.agent_role`, `TraceStep.task_role`, `TraceStep.status`, `TraceStep.timing`, `TraceStep.failure_category`, and `TraceStep.generation`; `Timing.start_utc_ns`, `Timing.end_utc_ns`, `Timing.start_monotonic_ns`, `Timing.end_monotonic_ns`, `Timing.elapsed_ns`, `Timing.duration_ms`, `Timing.clock_resolution`, `Timing.basis`, `Timing.end_basis`, and `Timing.limitations`; `GenerationMetadata.model_id`, `GenerationMetadata.call_ordinal`, `GenerationMetadata.purpose`, `GenerationMetadata.message_count`, `GenerationMetadata.input_size`, `GenerationMetadata.output_size`, `GenerationMetadata.size_unit`, `GenerationMetadata.structured_output_requested`, `GenerationMetadata.structured_output_status`, `GenerationMetadata.claim_count`, and `GenerationMetadata.usage`; `UsageDetails.input_tokens`, `UsageDetails.output_tokens`, `UsageDetails.total_tokens`, `UsageValue.count`, `UsageValue.origin`, and `UsageValue.method`; and `SourceReference.source_ref`, `SourceReference.rank`, `SourceReference.similarity_score`, and `SourceReference.cited_claim_ordinals`.
- [ ] T008 Extend permission storage and in-memory authorization in `app/observability.py` and `app/storage.py` for `DisclosureAuthorization.destination`, `DisclosureAuthorization.disclosure_version`, `DisclosureAuthorization.route_epoch`, `DisclosureAuthorization.process_token`, `DisclosureAuthorization.local_confirmation`, `DisclosureAuthorization.request_id`, `DisclosureAuthorization.evaluation_fields_version`, and `DisclosureAuthorization.fields_confirmed` from [data-model.md](data-model.md#canonical-field-identifiers); use additive atomic schema/approval transactions and fail closed after interrupted or invalid updates.
- [ ] T009 Implement validated trace envelopes and owner-only lifecycle state in `app/question_jobs.py` for `TraceEnvelope.kind`, `TraceEnvelope.version`, `TraceEnvelope.request_id`, `TraceEnvelope.trace_id`, `TraceEnvelope.root_observation_id`, `TraceEnvelope.sequence`, `TraceEnvelope.observation`, `TraceEnvelope.loss_reason`, `TraceEnvelope.outcome`, and `TraceEnvelope.evaluation_candidates`, plus `OwnedTraceRecord.trace_record`, `OwnedTraceRecord.start_stamp`, `OwnedTraceRecord.permission_context`, `OwnedTraceRecord.evaluation_verifier`, `OwnedTraceRecord.outcome`, `OwnedTraceRecord.dispatch_attempted`, `OwnedTraceRecord.last_user_activity_monotonic_ns`, `OwnedTraceRecord.retention_deadline_monotonic_ns`, `OwnedTraceRecord.private_context_released`, and `OwnedTraceRecord.retention_state` from [data-model.md](data-model.md#canonical-field-identifiers).

**Checkpoint**: Typed records, authorization, and worker ownership are stable before story implementation.

---

## Phase 3: User Story 1 - Inspect an Authorized Question Workflow (Priority: P1) - MVP

**Goal**: Produce one truthful, privacy-preserving question trace with actual task/generation relationships and safe export outcomes.

**Independent Test**: Deterministic complete, partial, abstained, no-knowledge, failed, retry, and worker-loss fixtures produce one root and the expected observations; unauthorized/revoked cases dispatch nothing and export failures preserve the answer or original failure.

### Tests for User Story 1

- [ ] T010 [P] [US1] Add native OTLP decoding and exact timestamp/ID/parent tests to `tests/unit/test_observability.py`, including sensitive-sentinel scans and HTTP/partial-ingestion/encoding failure cases.
- [ ] T011 [P] [US1] Add actual Ollama chat-attempt, retry, missing/invalid usage, measured-zero, estimate, and malformed-output tests to `tests/unit/test_local_model.py`.
- [ ] T012 [P] [US1] Add task/generation nesting and skipped-verifier tests to `tests/unit/test_question_workflow.py`.
- [ ] T013 [P] [US1] Add retrieved/cited role, rank, uncited source, repeated citation, provenance replacement, and eligibility diagnostics tests to `tests/unit/test_question_observability.py`.
- [ ] T014 [P] [US1] Add terminal-versus-exit race, bounded-envelope, revocation, 1,799/1,800-second retention, explicit-activity, private-release, ASGI lifespan startup/shutdown, and process-exit maintenance fallback tests to `tests/unit/test_question_jobs.py` and `tests/unit/test_server.py`.
- [ ] T015 [P] [US1] Add renewed disclosure, process-lifetime confirmation, per-request evaluation confirmation, and disabled/unavailable/failed/unconfirmed UI-state tests to `tests/integration/test_question_ui.py`.

### Implementation for User Story 1

- [ ] T016 [US1] Capture model identity and one usage record per actual Ollama chat attempt in `app/local_model.py`, preserving provider zeros and labeling missing/invalid values unavailable rather than inventing counts.
- [ ] T017 [US1] Scope executed Crew drafting and verification observations in `app/question_workflow.py` with controlled responsible task/agent roles; do not create verifier generations for empty or wholly uncited drafts.
- [ ] T018 [P] [US1] Implement private source mapping and verified evaluation projection in `app/evaluation.py` using `SourceMapping.source_ref`, `SourceMapping.retrieval_stamp`, `EvaluationTracePayload.case_id`, `EvaluationTracePayload.question`, `EvaluationTracePayload.retrieved_source_ids`, `EvaluationTracePayload.cited_source_ids`, `EvaluationTracePayload.fields_confirmed`, `EvaluationSourceIdentity.source_ref`, `EvaluationSourceIdentity.filename`, and `EvaluationSourceIdentity.chunk_id` from [data-model.md](data-model.md#canonical-field-identifiers).
- [ ] T019 [US1] Replace only the Langfuse sink serialization/transport internals in `app/observability.py` with native historical OTLP spans and the guarded HTTP mapping in `specs/004-langfuse-trace-evidence/contracts/trace-export.md`; keep app export status unconfirmed after accepted dispatch.
- [ ] T020 [US1] Add retrieval, task, generation, freshness, outcome, and source-role observations to `run_question_request` and `app/question_jobs.py` while keeping source mappings and prompts out of worker envelopes.
- [ ] T021 [US1] Implement owner terminal merge, exactly-one dispatch guard, crash/timeout/cancel minimal failure, 1,800-second idle retention, explicit-activity callbacks, and private-context release in `app/question_jobs.py`.
- [ ] T022 [US1] Update renewal/disclosure and per-request evaluation consent controls in `app/ui.py`, and wire registry maintenance startup/shutdown plus process-exit fallback in `app/server.py`, preserving answer retention and existing submission, rerun, cancellation, no-tracing, ASGI lifecycle, and close/join behavior.
- [ ] T023 [US1] Preserve direct-run and evaluator call compatibility in `scripts/evaluate_feature_002.py` and `app/question_jobs.py` without downloading models, polling delivery, generating reports, or granting implicit authorization.
- [ ] T024 [US1] Update narrowly affected Feature 002 requirements and workflow contract in `specs/002-grounded-question-answering/spec.md` and `specs/002-grounded-question-answering/contracts/question-workflow.md`; preserve Feature 001 allowlists and do not broaden standalone retrieval/upload fields.

**Checkpoint**: User Story 1 is complete only when T010-T024 pass the focused offline suite and a trace warning never replaces the answer or original application failure.

---

## Phase 4: User Story 2 - Verify a Successful Persisted Trace (Priority: P1)

**Goal**: Classify separate live-run evidence correctly while keeping application delivery status unconfirmed.

**Independent Test**: Deterministic evidence fixtures distinguish matching persisted traces from queue/flush-only records and enforce failed versus unverified versus confirmed precedence. Live acceptance remains separately gated.

### Tests for User Story 2

- [ ] T025 [P] [US2] Add evidence classification, missing retention, mismatched correlation/revision, failed answer, lost required observation, unavailable usage, and persistence-only fixtures to `tests/unit/test_feature_002_evaluation.py`.
- [ ] T026 [P] [US2] Add opt-in live trace fixture guards to `tests/integration/test_live_question_trace.py` while preserving credential, service, destination, and socket approvals outside normal offline execution.

### Implementation for User Story 2

- [ ] T027 [US2] Add a pure evidence validator and typed classification helper in `app/evaluation.py` for `SuccessfulRunEvidence.classification`, `SuccessfulRunEvidence.revision`, `SuccessfulRunEvidence.working_tree`, `SuccessfulRunEvidence.case_id`, `SuccessfulRunEvidence.request_id`, `SuccessfulRunEvidence.trace_id`, `SuccessfulRunEvidence.trace_url`, `SuccessfulRunEvidence.destination`, `SuccessfulRunEvidence.execution_time`, `SuccessfulRunEvidence.inspection_time`, `SuccessfulRunEvidence.answer_status`, `SuccessfulRunEvidence.citations`, `SuccessfulRunEvidence.observation_coverage`, `SuccessfulRunEvidence.retained_evidence`, `SuccessfulRunEvidence.scope_and_limitations`, `SuccessfulRunEvidence.blockers`, `SuccessfulRunEvidence.approvals`, `SuccessfulRunEvidence.persistence_status`, and `SuccessfulRunEvidence.coverage_status` from [data-model.md](data-model.md#canonical-field-identifiers).
- [ ] T028 [US2] Align `specs/004-langfuse-trace-evidence/contracts/successful-run-evidence.md` and `specs/004-langfuse-trace-evidence/quickstart.md` with the implemented artifact fields, approval attestations, coverage precedence, and sanitized-retention rules.
- [ ] T029 [US2] Obtain separate approvals for the model run, any service operation, destination export and metadata scope, evaluation fields, destination inspection, and evidence retention before performing the live procedure in `specs/004-langfuse-trace-evidence/quickstart.md` and `specs/004-langfuse-trace-evidence/contracts/successful-run-evidence.md`.
- [ ] T030 [US2] With T029 approval, submit the original `orchard-hives` case through the application and have the authorized evaluator independently match and inspect the resulting persisted Langfuse trace according to `specs/004-langfuse-trace-evidence/quickstart.md` and `specs/004-langfuse-trace-evidence/contracts/successful-run-evidence.md`; do not infer delivery from flush, queue status, operation ID, or an application action.
- [ ] T031 [US2] Retain only an approved sanitized evidence summary or screenshot and record the actual trace ID/URL, opaque request ID, revision, times, answer/citations, coverage, limitations, approvals, and blockers in `reports/feature-004-successful-run-evidence.json`.
- [ ] T032 [US2] Validate T031 against `specs/004-langfuse-trace-evidence/contracts/successful-run-evidence.md`; mark confirmed only after all qualifying criteria and safe retention are established, otherwise use the required failed or unverified classification.

**Checkpoint**: US2 live completion depends on T029-T032. Offline evidence support alone never establishes destination persistence or successful-run qualification.

---

## Phase 5: User Story 3 - Reproduce Setup and Verify Offline (Priority: P2)

**Goal**: Provide deterministic offline verification and reproducible setup/no-tracing instructions.

**Independent Test**: Clean-environment offline checks run with no credentials, downloads, live services, or external network calls; documentation accurately describes setup and no-tracing behavior.

### Tests and Documentation for User Story 3

- [ ] T033 [P] [US3] Audit and extend `tests/conftest.py` for no-credential fixtures and exact loopback transport registration without weakening the network guard.
- [ ] T034 [P] [US3] Update `README.md` with supported local Langfuse setup, loopback-only deployment, credential handling, renewed disclosure, no-tracing operation, trace discovery, retention, shutdown, and troubleshooting; do not claim live evidence.
- [ ] T035 [P] [US3] Update `.env.example` for actual supported host/key configuration and explicitly document that credentials are not auto-loaded or inferred.
- [ ] T036 [US3] Align all focused offline commands and operator prerequisites in `specs/004-langfuse-trace-evidence/quickstart.md` with implemented test selectors and the evidence procedure.
- [ ] T037 [US3] Verify `.github/workflows/ci.yml` keeps Python 3.11/3.12/3.13 Windows/Linux coverage and all live checks opt-in; change only feature-required selectors.
- [ ] T038 [US3] Add or adjust no-tracing and preserved answer/rerun/revocation UI coverage in `tests/integration/test_question_ui.py` and `tests/integration/test_upload_ui.py`.

**Checkpoint**: US3 passes offline without starting model or observability services.

---

## Phase N: Polish and Cross-Cutting Concerns

**Purpose**: Reconcile implementation, run the full offline suite, and report live/CI status truthfully.

- [ ] T039 [P] Reconcile `specs/004-langfuse-trace-evidence/spec.md`, `plan.md`, `data-model.md`, `contracts/`, and directly affected earlier contracts against the implementation.
- [ ] T040 [P] Run unchanged regression coverage in `tests/unit/test_server.py`, `tests/unit/test_retrieval.py`, `tests/integration/test_question_storage.py`, `tests/integration/test_upload_ui.py`, and `tests/integration/test_trace_permission.py`.
- [ ] T041 Run `uv lock --check`, the full offline pytest suite, `ruff check app tests scripts`, `ruff format --check app tests scripts`, and the project Pyright check; record only actual results.
- [ ] T042 Separately record local offline status, all six CI matrix results or unavailable CI, live-evidence classification, remaining blockers, and approved/complete scope in `specs/004-langfuse-trace-evidence/tasks.md`.
- [ ] T043 Confirm FR-001-FR-025 and SC-001-SC-008 against the evaluated revision in `specs/004-langfuse-trace-evidence/tasks.md`; leave live-evidence criteria incomplete until T029-T032 establish approved actual evidence.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; start immediately.
- **Foundational (Phase 2)**: Depends on setup completion; blocks all user stories.
- **User Story 1 (Phase 3)**: Depends on foundational completion and is the MVP increment.
- **User Story 2 (Phase 4)**: Depends on US1 interfaces; live tasks additionally require separate approvals.
- **User Story 3 (Phase 5)**: Depends on foundational completion and can proceed in parallel with US1/US2 offline work.
- **Polish (Phase N)**: Depends on all desired implementation and offline verification work.

### User Story Dependencies

- **US1**: No dependency on US2 or US3 after foundational work.
- **US2**: Uses US1 trace/evidence interfaces and US3 setup guidance; live evidence is not inferred from US1 tests.
- **US3**: No dependency on live evidence; it is independently testable offline.

### Parallel Opportunities

- T004-T006 can run in parallel after T001-T003.
- T010-T015 can run in parallel after T009.
- T018 and T023 can proceed after their source/evaluator dependencies are stable.
- T025-T026 can run in parallel for US2 offline support.
- T033-T035 can run in parallel for US3 documentation/test infrastructure.
- T039-T40 can run in parallel after implementation verification.

## Parallel Example: User Story 1

```text
T010: Decode OTLP and verify exact historical IDs/times.
T011: Verify actual chat attempts and usage attribution.
T012: Verify task/generation nesting and skipped verifier behavior.
T013: Verify source retrieval/citation roles.
T014: Verify owner loss/race/retention behavior.
T015: Verify renewal and UI state behavior.
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Complete setup and foundational trace/permission/worker contracts.
2. Implement and verify US1 with deterministic offline tests.
3. Stop and validate US1 independently.
4. Do not start live model or Langfuse work unless separate approvals exist.

### Incremental Delivery

1. Complete setup and foundational phases.
2. Add US1 and verify privacy, timing, source roles, failures, and export isolation.
3. Add US2 offline evidence support and setup documentation.
4. Complete US3 offline reproducibility.
5. Request independent live approvals only for the separately authorized US2 procedure.

### Parallel Team Strategy

1. Foundation work: typed trace, permission, and owner-envelope owners.
2. After foundation:
   - Developer A: US1 collector/export implementation.
   - Developer B: US1 worker/source/UI integration.
   - Developer C: US2 evidence validator and US3 documentation/offline checks.
3. Live evidence remains a sequential evaluator-owned procedure, not parallel implementation work.
