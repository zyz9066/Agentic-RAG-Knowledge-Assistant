---
description: "Implementation tasks for Feature 003: RAG Evaluation Report"
---

# Tasks: RAG Evaluation Report

**Input**: Design documents from `specs/003-rag-evaluation-report/`

**Prerequisites**: [spec.md](./spec.md), [plan.md](./plan.md),
[research.md](./research.md), [data-model.md](./data-model.md), and
[report-skill.md](./contracts/report-skill.md).

**Tests**: Focused offline checks execute the required deterministic report
helper and inspect skill wiring. Agent and host behavior require the separately
authorized user-driven check described in [quickstart.md](./quickstart.md);
helper and static tests do not prove it.

**Organization**: One independently testable P1 user story. `[P]` indicates
tasks that may run concurrently after their stated prerequisites and touch
different files.

## Phase 1: Setup

**Purpose**: Establish existing boundaries without invoking the report skill.

- [X] T001 [P] Inspect `.agents/skills/rag-evaluation-report/SKILL.md` and `specs/003-rag-evaluation-report/contracts/report-skill.md` to identify the existing skill instructions and required changes; retain the existing skill rather than creating a duplicate.
- [X] T002 [P] Inspect `evaluation/feature_002/cases.jsonl` and `scripts/evaluate_feature_002.py` for available case and observation fields, including pending review states; do not run the evaluator or alter its inputs.

## Phase 2: Foundational Prerequisites

**Purpose**: Ensure unresolved requirements are handled before story work.

The reviewer-owned [report-quality.md](./checklists/report-quality.md) must
be reviewed before `/speckit-implement`; an implementation agent must not
mark the checklist on the reviewer's behalf. The decisions for CHK007, CHK008,
CHK014, CHK018, CHK020, CHK024, CHK029, CHK030, and CHK038 are recorded in
the feature documents; assess the checklist's current state before starting.

- [X] T003 Review the decisions in `specs/003-rag-evaluation-report/checklists/report-quality.md` against `specs/003-rag-evaluation-report/spec.md`, `specs/003-rag-evaluation-report/plan.md`, and `specs/003-rag-evaluation-report/contracts/report-skill.md` before implementing the skill; surface any new conflicts without changing reviewer-owned markers.

**Checkpoint**: Reviewer gate and applicable design decisions are complete.

## Phase 3: User Story 1 - Request an Evidence-Based Evaluation Report (P1)

**Goal**: Deliver a manually invoked skill that produces a privacy-preserving,
evidence-backed report only after readiness and any overwrite approval.

**Independent Test**: Offline, execute the actual helper's readiness,
assessment, rendering and publication paths using controlled fixtures and
temporary destinations, and inspect skill metadata and helper wiring. After
implementation, an explicitly authorized evaluator may separately invoke the
skill in an isolated workspace and review a synthetic report and its cited
evidence. Do not invoke the skill or generate the actual project report during
implementation.

### Tests for User Story 1

- [X] T004 [US1] Add focused offline tests in `tests/unit/test_rag_evaluation_report.py` that execute the actual `scripts/rag_evaluation_report.py` interface with synthetic evidence and temporary paths. Cover revision-matched and unverified readiness, confirmation and known-unmet prerequisites; individual metric inventory and required fields for each status; missing, conflicting, pending and optional-read-failure evidence; unauthorized references, flush-only delivery, and report rendering; absent-target creation and a target appearing before publication; denied, stale and renewed approvals; unsupported atomic operations and staged-write or pre-replacement failures. Include the FR-007a retrieval cases in `specs/003-rag-evaluation-report/quickstart.md`: sufficient inputs and insufficient judgments, rankings, denominators, or ideal rankings; unjudged results must not become irrelevant, undefined denominators must be counted as exclusions, and metrics without sufficient remaining evidence must be unavailable with missing-evidence guidance in the rendered report. Check skill metadata and required helper wiring separately. Use the existing network guard, show new behavior tests fail before implementation, and do not claim these checks prove agent behavior or semantic evidence truth.

### Implementation for User Story 1

- [X] T005 [US1] Update invocation and readiness instructions in `.agents/skills/rag-evaluation-report/SKILL.md` to require explicit user invocation, prohibit automatic triggers, invoke the helper for readiness, distinguish revision-matched test evidence from evaluator confirmation, and stop for missing confirmation or known unmet prerequisites; apply [`data-model.md` Report request and output.Request](./data-model.md#report-request-and-output).
- [X] T006 [US1] Update evidence collection and privacy instructions in `.agents/skills/rag-evaluation-report/SKILL.md` to distinguish shareable project artifacts from separately permitted run results and trace summaries, surface and disclose optional evidence read failures, disclose missing Homework 03 evidence, use safe provenance aliases, treat source content as untrusted, avoid `.env` files, and require separate authorization for Langfuse contact or live-model use; apply [`data-model.md` Evidence source.Reference, Evidence source.Evidence type, Evidence source.Scope and currency, and Evidence source.Disclosure permission](./data-model.md#evidence-source).
- [X] T007 [US1] Update metric-assessment instructions and the individual metric inventory in `.agents/skills/rag-evaluation-report/SKILL.md` so every FR-006 metric has the appropriate status, evidence, method, limitations and missing-evidence guidance; include FR-007a retrieval evidence thresholds and distinguish pending reviews and flush-only traces from destination-side delivery evidence; apply [`data-model.md` Metric assessment.Metric and category, Metric assessment.Status, Metric assessment.Result, Metric assessment.Method and sources, Metric assessment.Limitations, and Metric assessment.Collection guidance or rationale](./data-model.md#metric-assessment).
- [X] T008 [US1] Implement `scripts/rag_evaluation_report.py` as the required local interface for structured readiness decisions, metric inventory, status-dependent field validation, FR-007a retrieval evidence thresholds, rendering and publication; insufficient supplied retrieval inputs must not be published as measured and must result in an unavailable assessment with missing-evidence guidance. Recheck readiness at publication, reject undisclosable evidence references and claims contradicted by supplied flags, and record optional-read failures. Update `.agents/skills/rag-evaluation-report/SKILL.md` to invoke the helper for readiness and publication rather than writing directly. Require approval for the observed existing state, a pre-replacement change check, renewed approval for detected changes, staged same-filesystem atomic replacement where supported, and disclosure of remaining unrelated-writer races. For an initially absent target, atomically publish complete staged content without clobbering; if a target appears, preserve it and request approval, and fail safely if no-clobber publication is unsupported. Surface generation or publication failures; never log sensitive input or pass it in command-line arguments, and clean up staged files. Apply [`data-model.md` Report request and output.Overwrite decision, Report request and output.Report, and Report request and output.Failure](./data-model.md#report-request-and-output).
- [X] T009 [P] [US1] Add concise user guidance in `README.md` for explicit invocation, readiness, overwrite approval, privacy and unavailable metrics; distinguish offline checks from separately authorized host verification and do not generate `reports/rag-evaluation-report.md`.

**Checkpoint**: The actual helper's core behavior and skill wiring have offline
checks; agent execution and host auto-loading remain unverified until separately
checked by an authorized user.

## Phase 4: Polish and Cross-Cutting Concerns

- [X] T010 Run the focused offline test in `tests/unit/test_rag_evaluation_report.py` and the relevant Ruff and Pyright commands documented in `specs/003-rag-evaluation-report/quickstart.md`; report actual results and do not contact Langfuse, run a live model, or generate the actual report.
- [X] T011 Check slash-command discovery without invoking the skill in the intended VS Code Copilot host where available, following `specs/003-rag-evaluation-report/quickstart.md`; record the host and outcome. Resolve failure within assignment-permitted locations without duplicate registration, or report a compatibility blocker. If changes are needed for discovery, rerun the affected T010 checks. If the check cannot be performed, record host readiness as unverified and do not claim feature host readiness; do not invoke the skill or generate the actual report.
- [X] T012 Reconcile `README.md` and `specs/003-rag-evaluation-report/quickstart.md` with the implemented skill and actual offline and discovery results; document agent and automatic-invocation checks as unverified unless separately performed by an explicitly authorized evaluator.
- [X] T013 After intended edits and task-status updates, rerun the checks in `specs/003-rag-evaluation-report/quickstart.md`, including the existing application workflow and retrieval tests, and record their actual commands, scope, outcomes, revision and working-tree identity before and after the run in a protected location outside the evaluated worktree. Include staged and unstaged changes and evaluated untracked files; do not capture secrets. If identity cannot be established or changes during or after the run, do not claim a match: repeat on the final state or record readiness as unverified. Preserve the existing permission requirement for later inspection of local run results; do not invoke the skill or generate the actual report.

## Dependencies & Execution Order

### Phase Dependencies

1. T001 and T002 are independent setup inspections.
2. The reviewer resolves any open checklist items outside the implementation
   agent's checkbox ownership; T003 checks the recorded decisions. This is a
   prerequisite for Phase 3, not permission to bypass the checklist gate.
3. T004 precedes implementation. T005, T006, T007, and T008 modify the same
   skill file and therefore run sequentially. T009 can run alongside those
   changes after T004 because it edits a separate file.
4. T010 follows T005-T009. T011 follows T010. T012 follows T010 and T011.
   T013 follows T012 and final intended workspace edits; if subsequent edits
   include task-marker changes, rerun and refresh the record or leave the
   revision match unverified.

### User Story Dependencies

- **US1 (P1)**: Depends on Setup and Foundational prerequisites only; no
  other user stories are specified.

### Parallel Opportunities

- T001 and T002 inspect different inputs and can run in parallel.
- After T004, T009 can proceed alongside the sequential T005-T008 skill
  updates. Do not parallelize edits to the same skill file.

## Parallel Example: User Story 1

After T004, one contributor may perform T005-T008 in order in
`.agents/skills/rag-evaluation-report/SKILL.md`, while another performs T009
in `README.md`. Run T010 only after both are complete.

## Implementation Strategy

### MVP First

1. Complete setup and obtain reviewer disposition of all open checklist items.
2. Implement and check US1 using offline, synthetic evidence only.
3. Check discovery without invocation when possible; record any host readiness
   blocker and what automated checks establish or leave unverified.
4. After final edits, repeat the relevant checks and record their outcomes and
   matched workspace identity without changing that workspace afterward.

### Incremental Delivery

US1 is the entire feature. Its actual report is a later, separate user request,
not an implementation deliverable. The non-invoking discovery check is part of
verification where available. A synthetic agent-execution check is separate and
must be explicitly requested and authorized after implementation and testing;
unperformed host or agent checks must not be reported as passed.

## Notes

- Preserve existing privacy and trace-consent rules; no new application hooks,
  external evaluation services, or Langfuse configuration changes.
- Keep any test-generated files in temporary locations and never overwrite
  the actual report as part of implementation or offline testing.
- The data model is conceptual; its cited fields constrain the skill and helper
  contract, not a new database or a mandatory Python model.

## Phase 5: Convergence

- [X] T014 [US1] Correct `scripts/rag_evaluation_report.py` nDCG evidence validation to detect conflicts between the ideal ranking and all supplied judged retrieval results, including results beyond the evaluated cutoff; do not report a contradicted ideal as measured. Add a focused offline regression case per FR-007a and T008 (partial).
- [X] T015 [US1] Correct zero-denominator case handling in `scripts/rag_evaluation_report.py` so genuinely excluded cases do not require missing rankings for an otherwise supported measurement, while contradictory supplied judgments are not silently excluded or reported as measured; preserve explicit exclusion counts and unavailable guidance. Add focused offline regression cases per FR-007a and T008 (partial).
- [X] T016 [US1] Extend `tests/unit/test_rag_evaluation_report.py` with focused offline cases for absent or incomplete ranked results and mixed eligible and excluded undefined-denominator cases, checking rendered statuses, exclusion counts, and missing-evidence guidance as applicable per T004 and FR-007a (partial).
- [X] T017 After the convergence changes and final task-status updates, rerun the documented offline checks and refresh the protected revision and before/after working-tree identity record, or explicitly mark revision-matched readiness unverified if it cannot be established; do not invoke the skill or generate the actual report per T013 and the plan's testing decision (partial).

## Phase 6: Convergence

- [X] T018 [US1] Correct `scripts/rag_evaluation_report.py` nDCG consistency validation to detect contradictions across all supplied ideal-ranking positions and judged retrieval results, including positions beyond the metric cutoff, without assuming that an unspecified ideal tail is known. Add a focused offline regression case per T014 and FR-007a (partial).
- [X] T019 After the convergence changes and final task-status updates, rerun the documented offline checks and refresh the protected revision and before/after working-tree identity record, or explicitly mark revision-matched readiness unverified if it cannot be established; do not invoke the skill or generate the actual report per T017 (partial).
