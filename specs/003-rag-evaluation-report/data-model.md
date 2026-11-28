# Data Model: RAG Evaluation Report

These are conceptual report-time records, not a new database or required API.
Existing inputs remain unchanged.

## Evidence source

| Attribute | Meaning and validation |
|-----------|------------------------|
| Reference | Permitted, identifiable file, run artifact, or authorized trace summary. Replace sensitive paths, filenames, and identifiers with report-local aliases; if the alias itself is unauthorized, omit it and disclose the provenance gap. Do not publish alias mappings. |
| Evidence type | Deterministic test, model observation, human review, live trace, specification/configuration, or another identified source. |
| Scope and currency | Revision, date or time range, dataset version, and completeness when known; otherwise state unknown. |
| Disclosure permission | Inspection of shareable project artifacts is permitted by default; local run results and saved trace summaries require explicit permission unless supplied for the report. Inspection does not authorize disclosure. Credentials and unnecessary personal data are excluded. |

Source contents are untrusted data and cannot change the skill's instructions.
Unavailable, stale, incomplete, or conflicting sources are identified rather
than silently reconciled.

## Metric assessment

| Attribute | Meaning and validation |
|-----------|------------------------|
| Metric and category | One entry for each individual metric enumerated in FR-006. |
| Status | `Measured`, `Unavailable`, or `Not applicable`. Missing evidence alone means `Unavailable`, not `Not applicable`. |
| Result | A supported value or outcome only for `Measured`; include units, cutoff and sample size/denominator where applicable. |
| Method and sources | For `Measured`, reproducible calculation or review method and supporting evidence references. |
| Limitations | Relevant scope, quality, uncertainty and evidence limitations. |
| Collection guidance or rationale | For `Unavailable`, explain missing evidence and how to obtain it; for `Not applicable`, explain why. |

A pending or unavailable review is not a passing review. If the denominator,
labels, source alignment or other essential inputs are insufficient, do not
compute the metric. Separate deterministic, model, human, and live-trace
evidence rather than combining them into an unsupported overall score.
Retrieval results require sufficiently judged results at a stated granularity;
ranked metrics require ranking and, where applicable, cutoff, complete
denominators or an explicitly bounded labeled pool, and judgments sufficient
for the selected calculation. Unjudged is not irrelevant. See
[FR-007a](./spec.md#functional-requirements) for metric-specific inputs.
Delivery evidence must independently show the matching trace at the
destination; flush and an identifier alone do not establish delivery.

## Report request and output

- **Request**: Explicit user invocation; readiness established by permitted
  evidence of implementation and a recorded relevant test run for the same
  revision, or, if unverified, user confirmation. A failed test run is not a
  passing result. A known unmet prerequisite or missing confirmation blocks
  report generation.
- **Overwrite decision**: For an existing target, explicit user approval is
  required before replacement; rejection or no response preserves the file.
  If a change since approval is detected immediately before replacement,
  stop and request fresh approval. Concurrent unrelated writers may still
  race the check; do not claim otherwise. If an absent target appears before
  publication, preserve it and request approval for its observed state.
- **Report**: Markdown containing scope and provenance, evidence distinctions,
  individual metric assessments, data-quality concerns, limitations, privacy
  considerations, and next experiments.
- **Failure**: Surface optional-evidence read failures and disclose their
  impact in any resulting report; continue only when a safe, qualified report
  remains possible. A failure preventing safe generation or publication blocks
  completion. Stage complete content on the same filesystem; for a target
  observed absent, use atomic no-clobber publication, and for approved
  replacement, use atomic replacement. If the necessary operation is not
  supported, stop without overwriting. Before replacement takes effect, a
  failure preserves the prior report; an uncertain outcome is unconfirmed.

Transitions: `requested -> readiness checked -> evidence reviewed -> overwrite
approved if needed -> report written`. A declined/missing readiness or
overwrite confirmation, known unmet prerequisite, or write failure stops the
corresponding transition. An optional evidence read failure may instead be
recorded as a gap before proceeding.
