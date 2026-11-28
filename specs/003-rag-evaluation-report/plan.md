# Implementation Plan: RAG Evaluation Report

**Branch**: `003-rag-evaluation-report` | **Date**: 2026-11-28 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/003-rag-evaluation-report/spec.md`

## Summary

Update the existing `.agents/skills/rag-evaluation-report/SKILL.md` rather
than creating a duplicate skill. Define an explicit, privacy-preserving
evidence review and report workflow, with readiness and overwrite approval
gates and an individual assessment for each assignment-suggested metric.
Verify the skill contract offline and document the separate, explicitly
authorized agent-execution check. Require a small deterministic helper for
readiness, metric validation, and report publication so core decisions can be
exercised offline; neither planning nor implementation generates the actual
report.

## Technical Context

**Language/Version**: Skill instructions in Markdown/YAML; Python 3.11 minimum
for project tests, with the existing `>=3.11,<3.14` dependency range.

**Primary Dependencies**: The supported Copilot skill host; existing pytest,
Ruff and Pyright tooling. The application pins Langfuse 5.2.0; this feature
does not change or require its SDK or configuration.

**Storage**: Existing local evidence files, optional authorized trace
summaries, and the user-approved Markdown report at
`reports/rag-evaluation-report.md`. Tests use isolated temporary paths.

**Testing**: Offline pytest checks execute the helper with synthetic data,
including metric-specific retrieval evidence thresholds, temporary paths, and
the existing network-denial fixture; metadata and skill wiring are also
checked. After all intended workspace edits, record actual check outcomes and
the tested revision and working-tree identity in a protected record outside
the evaluated worktree. If the state cannot be matched, readiness remains
unverified. Separate explicit human-driven checks cover agent behavior. No live
model or Langfuse call by default.

**Target Platform**: VS Code with the Copilot harness. Discovery of the
existing `.agents/skills` location and frontmatter behavior are not yet
verified; if discovery fails, resolve it within the assignment's permitted
locations without duplicate registrations, or report a compatibility blocker.
Repository checks run on the project's Windows/Linux environments.

**Project Type**: Repository-scoped, user-invocable agent skill for an existing
Python RAG application; no new application UI or service.

**Performance Goals**: Report-size and response-time targets are not specified
and are deferred until required by a user or deployment; do not omit required
metrics or claim an unmeasured service level.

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
| Modular Python architecture | Pass: change the skill rather than application orchestration. | Pass: a small local helper owns deterministic report decisions; no new agent or service. |
| Verifiable quality | Requires executable offline checks for core behavior. | Planned: test the actual helper offline; agent and host behavior remain separately unverified until authorized checks. |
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
└── tasks.md
```

### Source Code (repository root)

```text
.agents/skills/rag-evaluation-report/SKILL.md  # Existing skill to update
evaluation/feature_002/cases.jsonl             # Existing input, read-only
scripts/evaluate_feature_002.py                # Existing observation format
scripts/rag_evaluation_report.py               # Planned deterministic helper
tests/                                         # Focused offline behavior checks
reports/rag-evaluation-report.md               # Future user-requested output
README.md                                      # Focused usage guidance
```

**Structure Decision**: Keep the existing project skill and reuse existing
evaluation artifacts. Add one small local helper, focused tests and
documentation; do not introduce a new UI, database, external evaluator, or
application workflow. The skill must invoke the helper for readiness and
publication, passing structured inputs via standard input or private temporary
files rather than sensitive command-line arguments. The helper decides
readiness again at publication, validates all individual metric entries and
their status-dependent fields and FR-007a retrieval evidence thresholds using
the supplied structured inputs, rejects undisclosable references and claims
contradicted by supplied flags, renders the report from structured content, and
publishes it. It must not claim to verify the truth or disclosure authorization
of agent-supplied evidence or free text. The agent remains responsible for
obtaining user decisions and assessing evidence and privacy. Resolve any host
discovery failure within the assignment's permitted locations and retain one
registration. Stage report content in the same filesystem. For a target
observed absent, use an atomic no-clobber publication operation (such as
linking a closed staged file into
place where supported); if the target appears, preserve it and require fresh
approval. Never fall back to a partial or overwriting creation. For an approved
existing target, use atomic replacement when available; stop if the necessary
operation is unavailable. A pre-replace
change check detects some concurrent modifications but cannot prevent all
unrelated writers from racing it. Design details are in [research.md](./research.md),
[data-model.md](./data-model.md), and
[report-skill.md](./contracts/report-skill.md).

## Complexity Tracking

No constitution violations or exceptions.
