# Feature Specification: RAG Evaluation Report

**Feature Branch**: `003-rag-evaluation-report`

**Created**: 2026-11-28

**Status**: Draft

**Input**: User description: "Feature 003: RAG Evaluation Report"

## Clarifications

### Session 2026-11-28

- Q: How thoroughly should the report account for the individual metrics listed in the assignment? → A: Account for each individually as measured, unavailable, or not applicable, explaining unavailable and not-applicable cases.
- Q: If the skill cannot verify that the application has been implemented and tested, what should it do before generating a report? → A: Ask the evaluator to confirm; proceed only if confirmed, and disclose missing evidence.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Request an Evidence-Based Evaluation Report (Priority: P1)

As a project evaluator, I want to explicitly invoke a RAG evaluation report
after the application has been implemented and tested, so that I can assess
its measured quality, limitations, and next steps.

**Why this priority**: An evidence-based report provides a usable assessment
without presenting missing or inaccessible results as established facts.

**Independent Test**: Explicitly request a report using a controlled set of
available and missing evidence, then inspect the report and its cited sources.
This delivers an assessment without requiring live model or trace services.

**Acceptance Scenarios**:

1. **Given** the application has been implemented and tested and relevant
   evidence is available, **When** the evaluator explicitly invokes
   `rag-evaluation-report`, **Then** a Markdown report is produced at
   `reports/rag-evaluation-report.md` using that evidence.
2. **Given** a file upload, question, or implementation action completes,
   **When** no explicit evaluation-report request was made, **Then** the
   report skill is not invoked and no report is generated.
3. **Given** a relevant measurement and supporting evidence are available,
   **When** the report is generated, **Then** it identifies the result, source,
   measurement method, and relevant limitations.
4. **Given** an applicable metric cannot be measured from available evidence,
   **When** the report is generated, **Then** the metric is labeled unavailable
   and the report explains what evidence is needed to collect it.
5. **Given** an input, test result, or trace summary is missing or incomplete,
   **When** the report is generated, **Then** it identifies the gap and limits
   its conclusions accordingly.
6. **Given** evidence or configuration may contain sensitive information,
   **When** the report is generated, **Then** it excludes credentials and
   unauthorized content and does not access an external destination or run a
   live model without explicit authorization.
7. **Given** a report already exists at the target path, **When** a new report
   is requested, **Then** the evaluator is asked before it is overwritten;
   declining or not granting approval leaves the existing report unchanged.
8. **Given** only a successful trace flush is evidenced, **When** the report
   discusses trace delivery, **Then** it does not claim delivery is confirmed.
9. **Given** the assignment's suggested metrics, **When** the report is
   generated, **Then** each is individually marked measured, unavailable, or
   not applicable, with an explanation for unavailable or not-applicable
   metrics.
10. **Given** available evidence cannot verify implementation and testing,
    **When** the evaluator requests a report, **Then** the skill asks for
    confirmation and proceeds only if confirmed, disclosing the missing
    evidence without treating confirmation as a test result.

### Edge Cases

- If no usable evaluation evidence exists, the report identifies the missing
  evidence and unavailable measurements instead of claiming a passing result,
  provided the evaluator confirms implementation and testing.
- If implementation or testing is known not to have occurred, or confirmation
  is declined or not provided when required, no report is generated.
- If the Homework 03 report is missing or inaccessible, the report states
  that limitation and does not invent its contents.
- If evidence conflicts, is stale, incomplete, or lacks a suitable measurement
  method, the report describes the concern and avoids unsupported conclusions.
- If access to a trace destination or a live model is not authorized, the
  report proceeds using permitted evidence and labels the affected results
  unavailable.
- If a report cannot be written, the evaluator receives an explicit failure
  rather than a success claim.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Provide a skill named `rag-evaluation-report` with
  `user-invocable: true` and `disable-model-invocation: true`.
- **FR-002**: The skill MUST run only on an explicit user request for an
  evaluation report. Report generation MUST occur after implementation and
  testing; upload, question answering, and implementation MUST NOT trigger
  the skill automatically.
- **FR-002a**: If available evidence cannot verify implementation and testing,
  the skill MUST request evaluator confirmation that both occurred before
  generating a report. It MUST stop without confirmation or when either is
  known not to have occurred. Confirmation MUST NOT be presented as a test
  result; missing evidence MUST be disclosed.
- **FR-003**: The skill MUST produce a Markdown report at
  `reports/rag-evaluation-report.md` and request user approval before
  overwriting an existing report. Without approval, the existing report MUST
  remain unchanged.
- **FR-004**: The skill MUST review available project specifications, test
  results, evaluation cases and reviewed outcomes, relevant configuration,
  and authorized Langfuse trace summaries, reusing existing evaluation
  artifacts when available.
- **FR-005**: The skill MUST use the user's Homework 03 report as a basis for
  metric selection when available; otherwise it MUST disclose its absence
  without inventing its contents.
- **FR-006**: The report MUST assess each assignment-suggested metric
  individually as measured, unavailable, or not applicable. For unavailable
  metrics it MUST explain what evidence is needed to collect them; for
  not-applicable metrics it MUST explain why they do not apply. The suggested
  metrics are:
  - Retrieval: Recall@k, Precision@k, Hit Rate@k, MRR, nDCG, context relevance,
    and chunk coverage.
  - Generation/RAG quality: faithfulness/groundedness, answer relevance,
    context utilization, citation correctness, citation completeness, and
    unsupported-claim rate.
  - Task outcome: correctness against expected answer points, abstention
    quality, and human preference or rubric score.
  - Agent workflow: task success rate, tool/retrieval failure rate, number of
    retries, trace completeness, step latency, end-to-end latency, and
    cost/token usage.
  - Operations: upload success rate, indexing latency, query throughput, error
    rate, and resource usage.
  - Safety/privacy: prompt-injection detection rate, data leakage checks,
    secret exposure, and PII handling.
- **FR-007**: Every reported measured metric MUST identify its result,
  supporting source, measurement method, and relevant limitations. The report
  MUST NOT claim missing tests, datasets, or traces have passed or fabricate
  measurements.
- **FR-008**: The report MUST distinguish deterministic test results, model
  observations, human-reviewed outcomes, and live trace evidence; a successful
  trace flush alone MUST NOT be described as confirmed delivery.
- **FR-009**: The report MUST identify missing or incomplete evidence,
  data-quality concerns, limitations, privacy considerations, and recommended
  next experiments, and limit conclusions to what the evidence supports.
- **FR-010**: The skill MUST preserve existing privacy and consent rules;
  exclude secrets, unnecessary personal information, and document content or
  questions not authorized for disclosure; and MUST NOT contact Langfuse or
  run live models without explicit authorization.
- **FR-011**: The skill MUST surface report generation or writing failures
  explicitly and MUST NOT represent an incomplete report as successful.

### Key Entities *(include if feature involves data)*

- **Evidence source**: A permitted project artifact, reviewed outcome, or
  authorized trace summary, including its provenance and completeness.
- **Metric assessment**: A metric, its measured result and method when
  supported, evidence source and limitations, an unavailable status and the
  evidence needed to measure it, or a not-applicable status and rationale.
- **Evaluation report**: The resulting assessment, evidence distinctions,
  gaps, privacy considerations, and recommended experiments.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In all acceptance checks where readiness is established and any
  necessary overwrite approval is granted, an explicit report request
  produces a report at the designated location, while upload, question
  answering, and implementation alone produce none.
- **SC-002**: In all reviewed reports, 100% of measured metrics identify a
  source, method, result, and relevant limitations; 100% of assignment-suggested
  metrics have an individual assessment, and those marked unavailable or not
  applicable include collection guidance or a rationale, respectively.
- **SC-003**: In all generated reports with missing, incomplete, or conflicting
  evidence, the report discloses the gap or conflict and makes no unsupported
  passing or quality claim.
- **SC-004**: In all privacy and authorization checks, no secrets or
  unauthorized content appear in the report, and no external trace access or
  live-model execution occurs without explicit authorization.
- **SC-005**: In all overwrite checks, an existing report is changed only
  after approval; declining or withholding approval preserves it.
- **SC-006**: In all checks where implementation and testing cannot be
  verified, a report is generated only after evaluator confirmation and
  discloses the missing evidence.

## Assumptions

- The evaluator can explicitly invoke the skill and provide or authorize
  access to appropriate evidence; unavailable inputs do not prevent an honest
  report that documents the gaps once the readiness condition is met.
- Existing project consent and privacy rules govern which trace summaries and
  content may be reviewed or disclosed.
- Existing tests and evaluation artifacts are evidence of their own scope,
  not proof of overall application quality or live-service delivery.
- Redesigning upload, retrieval, question answering, trace consent, or external
  evaluation services, and changing Langfuse configuration without
  authorization, are out of scope.
