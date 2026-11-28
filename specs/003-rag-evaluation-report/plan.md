# Implementation Plan: RAG Evaluation Report

**Branch**: `003-rag-evaluation-report` | **Date**: 2026-11-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/003-rag-evaluation-report/spec.md`

## Summary

Update the existing `.agents/skills/rag-evaluation-report/SKILL.md` rather
than creating a duplicate skill. Define an explicit, privacy-preserving
evidence review and report workflow, with readiness and overwrite approval
gates and an individual assessment for each assignment-suggested metric.
Verify the skill contract offline and document the separate, explicitly
authorized agent-execution check; neither planning nor implementation
generates the actual report.

## Technical Context

**Language/Version**: Skill instructions in Markdown/YAML; Python 3.11 minimum
for project tests, with the existing `>=3.11,<3.14` dependency range.

**Primary Dependencies**: The supported Copilot skill host; existing pytest,
Ruff and Pyright tooling. The application pins Langfuse 5.2.0; this feature
does not change or require its SDK or configuration.

**Storage**: Existing local evidence files, optional authorized trace
summaries, and the user-approved Markdown report at
`reports/rag-evaluation-report.md`. Tests use isolated temporary paths.

**Testing**: Offline pytest contract checks with synthetic data and the
existing network-denial fixture; separate explicit human-driven checks for
agent behavior. No live model or Langfuse call by default.

**Target Platform**: Supported Copilot skill hosts; primary documented target
is VS Code. Repository checks run on the project's Windows/Linux environments.

**Project Type**: Repository-scoped, user-invocable agent skill for an existing
Python RAG application; no new application UI or service.

**Performance Goals**: No latency target specified; avoid claiming an
unmeasured service level.

**Constraints**: Explicit invocation and readiness; no live model or
Langfuse access without separate authorization; no secrets or unauthorized
content in the report; no actual report generated while implementing.

**Scale/Scope**: One report per explicit request; use available project
evidence and assess each metric in the specification, not a new evaluation
platform or continuously running service.

## Constitution Check

| Principle | Before research | Post-design |
|-----------|-----------------|-------------|
| Evidence and provenance | Pass: require sources, methods, limitations and abstention from unsupported claims. | Pass: metric and report contracts preserve evidence type and provenance; inputs are untrusted. |
| Security and privacy | Pass: explicit access/overwrite approval and content minimization. | Pass: no `.env` reads, external calls or model runs by default; report disclosure is separately constrained. |
| Modular Python architecture | Pass: change the skill rather than application orchestration. | Pass: reuse current evidence and keep deterministic test checks separate; no new agent or service. |
| Verifiable quality | Pass: offline checks and honest unavailable statuses. | Pass: automated contract checks are distinguished from agent behavior checks; missing live evidence is not a pass. |
| Observable, reliable workflows | Pass: preserve existing workflow tracing and inspect only permitted evidence. | Pass: no tracing redesign; distinguish flush from independently confirmed delivery and surface write errors. |

No constitution exception is proposed.

## Project Structure

### Documentation (this feature)

```text
specs/003-rag-evaluation-report/
├── spec.md
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── report-skill.md
└── tasks.md              # Future /speckit-tasks output; not created here
```

### Source Code (repository root)

```text
.agents/skills/rag-evaluation-report/SKILL.md  # Existing skill to update
evaluation/feature_002/cases.jsonl             # Existing input, read-only
scripts/evaluate_feature_002.py                # Existing observation format
tests/                                         # Focused offline contract checks
reports/rag-evaluation-report.md               # Future user-requested output
README.md                                      # Focused usage guidance
```

**Structure Decision**: Keep the existing project skill and reuse existing
evaluation artifacts. Add only focused tests and documentation needed for this
contract; do not introduce a new UI, database, external evaluator, or
application workflow. Design details are in [research.md](./research.md),
[data-model.md](./data-model.md), and
[report-skill.md](./contracts/report-skill.md).

## Complexity Tracking

No constitution violations or exceptions.
