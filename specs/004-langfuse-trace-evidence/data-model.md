# Feature 004 Data Model

Extend existing dataclasses and small interfaces; these are logical fields,
not a prescription to add a class for every row. All new public interfaces
must be typed. Unknown values are `None`/absent, not success-shaped defaults.

## Question trace / existing TraceRecord

| Field | Rule |
|---|---|
| `operation_id` / request ID | Existing random opaque 32-hex ID; immutable across worker/owner/UI |
| `trace_id` | Fixed 32-hex OTel/Langfuse ID; use the opaque request ID directly, never a content hash |
| `root_observation_id` | Random nonzero 16-hex span ID created once by owner |
| `name` | Controlled `question`; no question-derived name |
| `status` | Existing operation success/failure distinction |
| `outcome` | `complete`, `partial`, `abstained`, `no_knowledge`, `failed`; recorded separately from export status |
| `failure_category` | Existing safe error code or controlled worker/instrumentation category, never raw exception |
| `timing` | Owner request-lifecycle start/end, elapsed duration, clock precision/basis |
| `steps` | Bounded execution observations, unique IDs and validated parents |
| `sources` | Complete retrieved context and final-cited relationships using trace-local refs |
| `detail_state` | `complete` or `incomplete`; explicitly identify lost detail, not invented event counts |
| `evaluation_payload` | Optional separately confirmed, verified exceptional fields in a transient dispatch projection; never retained in a content-free terminal view |
| `export_status` | App: disabled/unavailable/failed/unconfirmed; never destination-confirmed |

The root covers actual accepted request lifecycle, including worker startup and
finalization, not only model time. Preserve independently observed child timing.
Existing Feature 001 operations retain their controlled fields and step sets;
question-only fields are not automatically added to their exported payloads.

## Execution observation / extended TraceStep

Fields: request ID, observation ID, parent observation ID, controlled name/type,
agent/task role when applicable, execution state, timing, optional safe failure,
and optional generation metadata.

Types/nesting:

```text
question (chain)
  retrieval (retriever)
  drafting (agent; task_role=drafting, agent_role=evidence-grounded-drafter)
    model-call-1 (generation)
    model-call-2 (generation, only if another actual attempt occurred)
  verification (span for deterministic filtering, if entered)
    evidence-verification (agent, only when the Crew task executes)
      model-call-1 (generation)
  freshness-check (span, if entered)
  outcome (span; actual terminal classification)
```

The existing drafting task has one agent and one task; one observation can
identify both without duplicating dispatch/execution. Generations belong under
that responsible task observation, not under a sibling workflow stage.
No verifier agent/generation is created for an empty or wholly uncited draft.
An outer deterministic verification stage may exist because that code did run.

States: `entered` -> `success` / `failed`; an interrupted entered step becomes
`incomplete`, with unavailable actual end/usage. Owner finalization is a real
outcome observation, not a fabricated completion of the child step.

Validation: no duplicate IDs, cycles, cross-request parent, unknown type/role,
generation outside a responsible task, or citation to a nonexistent source.
Parents may be retained as entered even when a terminal child update was lost.

## Timing

Capture start/end wall-clock epoch nanoseconds and monotonic ticks at the actual
boundaries; retain elapsed nanoseconds and display duration in milliseconds
with an explicit rounding policy. Clock resolution comes from the actual clock,
not from the integer's apparent nanosecond unit.

For a normal step the native OTLP timestamps match captured start/end. On a
wall-clock discontinuity, report the clock limitation; a monotonic-derived
timeline may be used only when marked as derived, never as a second measured
wall-clock timestamp. Do not silently clamp negative intervals.

For lost child ends, local actual end/duration remains unavailable. A closed
OTLP representation may use the owner's observed termination boundary only
with `end_basis=owner_termination_bound` and `execution_state=incomplete`;
that bound is not a measured child completion. Do not fabricate streaming
completion-start timestamps for the non-streaming Ollama response.

## Generation metadata and usage

One generation per entered chat attempt, including failures, retries and
conversion calls. Fields: model ID, within-task call ordinal, optional known
purpose, message count, input/output content size (`utf8_bytes`), whether native
structured output was requested, structured validation result when actually
performed, and applicable parsed claim count.

Size means the sum of serialized message content's UTF-8 bytes, not tokens,
complete HTTP payload size, or a content fingerprint. Count string input as one
message. Output size is measured from returned content; absent response is
unavailable. Task-level parsed claim counts must not be attributed retroactively
to an earlier generation unless that call's output was actually parsed.

Usage fields contain non-negative integers plus origin `provider`, `estimate`,
or `unavailable`, with method for estimates. Missing/invalid fields are absent.
Derive total only from available components; preserve provider-reported zeros.
Provider-only generation usage may populate Langfuse native usage fields;
estimates stay explicitly labeled in metadata, not provider accounting.
Parent/root summaries, if exposed, must be labeled derived summaries and must
not repeat generation tokens as additional accounted usage.

## Source reference and exceptional source projection

`source_ref`: random opaque trace-local value. Private mapping binds it to the
retrieved document/chunk/revision/digest for local validation only. Never export
that mapping, hashes, content, vectors, paths or stable IDs in ordinary mode.

Every retrieved item has a 1-based rank, optional finite similarity score,
and its source ref. Multiple citations to that item reuse the ref; final-cited
ref lists and safe claim ordinals describe relationships after freshness checks.
Similarity is not a relevance probability or quality metric.

Exceptional fields require an exact selected case, matching question, current
request-specific consent and renewed destination metadata approval.
`retrieved_source_ids` and `cited_source_ids` are separate verified entries
containing ref, approved bundled filename and chunk ID. Final cited entries are
a subset of that trace's retrieved entries. Eligibility compares full ordered
document chunks/pages and embedding configuration, and matches original
retrieval stamps under the current database snapshot.

Ineligible/unrelated entries stay opaque. Report safe omission categories and
counts without logging their names. An unreadable sample, name-only match,
private replacement or changed/restored revision cannot become eligible.

## Disclosure authorization

Existing tables keep destination grants and route epochs. Add a small
destination -> disclosure-version mapping; absent mapping is legacy.
Use a controlled version such as `question-metadata-v2`, plus separate
`evaluation-fields-v2` per-request consent.

Local metadata approval is held in the cached owner manager with its
process token, destination and route epoch, never persisted as local consent.
External metadata approval is durable only for the exact authorized destination.
No migration marks existing grants upgraded. Revoke clears matching approvals;
route changes invalidate the current local grant and in-flight route identity.

Schema initialization and stored approval changes are additive and atomic:
either the whole change commits or the last valid state remains. Never create
version approvals during schema migration. After interruption, validate prior
destination/route/scope permissions before use; unavailable/invalid validation
disables affected export and produces a safe recovery warning. A failed update
does not revoke an otherwise validated grant or authorize its uncommitted scope.
Publish local in-memory approval only after its supporting state is committed;
local confirmation remains process-bound and non-durable.

Question state transitions:

```text
not configured -> unavailable
configured, no destination approval -> disabled
legacy destination approval -> renewal required, question export disabled
current destination + expanded approval -> content-free eligible
above + current evaluation consent + verified sources -> evaluation projection
revoked/route changed -> disabled; no replay on later re-grant
accepted export -> unconfirmed
export/encoding/rejection failure -> failed, answer unchanged
```

Destination inspection and contentful evidence retention are separate human
approvals; they are not permission-table states and cannot change app status.

## Worker envelopes and owner record

Trace envelopes contain version, request/trace/root IDs, monotonically increasing
sequence, entered/completed safe observation or loss marker. No question,
prompt, answer, source identity mapping, config, credentials, raw exception,
or document content enters this channel.

The terminal envelope separately carries the existing local `AnswerOutcome`,
its content-free trace, and only explicitly confirmed evaluation candidates.
Private candidates are restricted to expected bundled sources and contain local
retrieval stamps needed for owner revalidation; they are never generic progress
metadata or automatically exported.

The owner keeps latest validated tree, start stamp, current permission/sink
references, optional local eligibility verifier, terminal result and dispatch
attempt marker. No durable request storage or cross-process approval token.

Additional owner-only lifecycle fields:

| Field | Rule |
|---|---|
| `last_user_activity_monotonic_ns` | Owner-sampled acceptance/latest explicit widget interaction; never a browser-supplied timestamp or scheduled-poll time |
| `retention_deadline_monotonic_ns` | Last explicit activity plus 1,800 seconds; not exported; expire at or beyond the deadline before considering a later activity event |
| `private_context_released` | True only after all tracing-only mappings, exceptional candidates/payload, request consent and request-owned permission/verifier references have been released |
| `retention_state` | `active`, `terminal_retained`, `expired`, `disposed`; expiry/disposal is irreversible for that request |

Private tracing context is released after terminal finalization and the one-time
export decision, including no dispatch, rejection or failure. Shared destination
approval is not cleared. The retained terminal view contains only content-free
trace/status/warnings and the minimal attempt guard. Release it on result
clearing/replacement, known session disposal, process exit or 30 idle minutes,
whichever comes first. If already idle-expired at finalization, do not retain it.
Abandoned active jobs still finalize under existing execution limits; inactivity
does not itself extend or cancel a request.

The owner schedules cleanup independently of browser polling. UI session state,
cached results and copied `AnswerOutcome` objects must not keep additional
trace trees, warnings or evaluation payloads alive after owner disposal.
Keep the existing answer/citation lifecycle and opaque request lookup identity;
render tracing from a transient owner view. Direct application callers use
the same disposal boundary. No expiry/activity fields enter the exported tree.
This is release of application-owned references, not secure memory erasure
or recall of previously rendered/delivered data.

## Successful-run evidence

Separate manually retained record: revision and working-tree identity,
case/request IDs, actual inspected trace ID/URL, cited answer status, permitted
citations, execution/inspection times, observed coverage, approved retained
summary/screenshot location, safe limitations, and evidence classification.

Additional fields:

| Field | Rule |
|---|---|
| `approvals` | Allowlisted evaluator attestations: `model_run`, `service_operation`, `destination_export`, `metadata_scope`, `evaluation_fields`, `inspection`, `retention`; values are `bool` or `None` (unknown), never inferred from a successful call |
| `persistence_status` | `unconfirmed` or `confirmed`; confirmed only from authorized matching destination inspection, independent of qualification |
| `coverage_status` | `complete`, `incomplete`, `unverified`; complete requires every required executed observation/call and valid nesting/timing/available metadata/source roles; known missing/invalid required detail is incomplete; absent/inconclusive inspection is unverified |

Classify in order: `confirmed` only when every applicable approval, supported
cited application answer, matching persistence, complete required coverage and
safe retained evidence are established; otherwise `failed` for definitive
answer/instrumentation failure, including known lost required observations,
even if inspection/retention is also missing; otherwise `unverified`.
An unmatched/temporarily absent trace alone is unverified. Missing provider
usage, truthfully identified, does not make coverage incomplete. Skipped calls
remain absent. A persisted trace can therefore have a failed/unverified
demonstration classification. The app export status never becomes confirmed.
The six run/export/disclosure/inspection/retention attestations are mandatory
for this demonstration. `service_operation` is additionally required if
preparation/startup/download operations were performed; if not applicable,
state that fact in scope rather than invent an approval. The evaluator
establishes applicable approvals; the validator does not grant them.

Confirmed records require every applicable artifact field; failed/unverified
records keep unavailable identity/timing/evidence absent rather than guessed.
Store no artifact without the applicable retention permission. The pure
validator checks supplied facts/attestations, not their live authenticity;
only the authorized evaluator procedure supplies real evidence.
Offline recording, an app operation ID or an accepted export cannot qualify.
Confirmation applies only to that request/revision. See the
[evidence contract](contracts/successful-run-evidence.md).

## Canonical Field Identifiers

The following logical `Entity.field` identifiers name the fields described
above for precise task traceability. They do not prescribe Python class layouts.
The linked definitions include the accepted CHK032/038/039/040 policies;
reviewer reassessment remains separate. Regenerate task citations for the
new lifecycle/evidence fields before implementation.

| Canonical field identifiers | Definition and constraints |
|---|---|
| `TraceRecord.operation_id`, `TraceRecord.trace_id`, `TraceRecord.root_observation_id`, `TraceRecord.name`, `TraceRecord.status`, `TraceRecord.outcome`, `TraceRecord.failure_category`, `TraceRecord.timing`, `TraceRecord.steps`, `TraceRecord.sources`, `TraceRecord.detail_state`, `TraceRecord.evaluation_payload`, `TraceRecord.export_status` | [Question trace](#question-trace--existing-tracerecord), including identity formats, controlled states, optional exceptional fields and bounded observations. |
| `TraceStep.operation_id`, `TraceStep.observation_id`, `TraceStep.parent_id`, `TraceStep.name`, `TraceStep.observation_type`, `TraceStep.agent_role`, `TraceStep.task_role`, `TraceStep.status`, `TraceStep.timing`, `TraceStep.failure_category`, `TraceStep.generation` | [Execution observation](#execution-observation--extended-tracestep), including request-scoped relationships, controlled roles/types, incomplete states and applicable metadata. |
| `Timing.start_utc_ns`, `Timing.end_utc_ns`, `Timing.start_monotonic_ns`, `Timing.end_monotonic_ns`, `Timing.elapsed_ns`, `Timing.duration_ms`, `Timing.clock_resolution`, `Timing.basis`, `Timing.end_basis`, `Timing.limitations` | [Timing](#timing), including actual boundary measurements, declared precision, derived bounds and unavailable child completion. |
| `GenerationMetadata.model_id`, `GenerationMetadata.call_ordinal`, `GenerationMetadata.purpose`, `GenerationMetadata.message_count`, `GenerationMetadata.input_size`, `GenerationMetadata.output_size`, `GenerationMetadata.size_unit`, `GenerationMetadata.structured_output_requested`, `GenerationMetadata.structured_output_status`, `GenerationMetadata.claim_count`, `GenerationMetadata.usage` | [Generation metadata and usage](#generation-metadata-and-usage), including applicable/unknown purpose, UTF-8 content sizes, actual validation and parsed claim-count attribution. |
| `UsageDetails.input_tokens`, `UsageDetails.output_tokens`, `UsageDetails.total_tokens`, `UsageValue.count`, `UsageValue.origin`, `UsageValue.method` | [Generation metadata and usage](#generation-metadata-and-usage), including nullable counts, non-negative values, provider/estimate/unavailable origins, estimate methods and nonduplicated derived totals. |
| `SourceReference.source_ref`, `SourceReference.rank`, `SourceReference.similarity_score`, `SourceReference.cited_claim_ordinals` | [Source reference](#source-reference-and-exceptional-source-projection), including trace-local identity, ordering, optional finite score and final citation relationships. |
| `SourceMapping.source_ref`, `SourceMapping.retrieval_stamp` | [Private source mapping](#source-reference-and-exceptional-source-projection), including local-only original document/chunk/revision/digest provenance; never ordinary export or progress content. |
| `EvaluationTracePayload.case_id`, `EvaluationTracePayload.question`, `EvaluationTracePayload.retrieved_source_ids`, `EvaluationTracePayload.cited_source_ids`, `EvaluationTracePayload.fields_confirmed` | [Exceptional source projection](#source-reference-and-exceptional-source-projection) and [disclosure authorization](#disclosure-authorization), including exact case/question, request-specific confirmation and verified retrieved/cited subsets. |
| `EvaluationSourceIdentity.source_ref`, `EvaluationSourceIdentity.filename`, `EvaluationSourceIdentity.chunk_id` | [Exceptional source projection](#source-reference-and-exceptional-source-projection), including expected bundled sources, full provenance and no unrelated identifiers. |
| `DisclosureAuthorization.destination`, `DisclosureAuthorization.disclosure_version`, `DisclosureAuthorization.route_epoch`, `DisclosureAuthorization.process_token`, `DisclosureAuthorization.local_confirmation`, `DisclosureAuthorization.request_id`, `DisclosureAuthorization.evaluation_fields_version`, `DisclosureAuthorization.fields_confirmed` | [Disclosure authorization](#disclosure-authorization), including destination/scope/epoch binding, non-persisted local confirmation and separate per-request content approval. |
| `TraceEnvelope.kind`, `TraceEnvelope.version`, `TraceEnvelope.request_id`, `TraceEnvelope.trace_id`, `TraceEnvelope.root_observation_id`, `TraceEnvelope.sequence`, `TraceEnvelope.observation`, `TraceEnvelope.loss_reason`, `TraceEnvelope.outcome`, `TraceEnvelope.evaluation_candidates` | [Worker envelopes](#worker-envelopes-and-owner-record) and the [worker contract](contracts/question-worker.md#pipe-messages), including discriminated contents, bounded updates and excluded progress data. |
| `OwnedTraceRecord.trace_record`, `OwnedTraceRecord.start_stamp`, `OwnedTraceRecord.permission_context`, `OwnedTraceRecord.evaluation_verifier`, `OwnedTraceRecord.outcome`, `OwnedTraceRecord.dispatch_attempted`, `OwnedTraceRecord.last_user_activity_monotonic_ns`, `OwnedTraceRecord.retention_deadline_monotonic_ns`, `OwnedTraceRecord.private_context_released`, `OwnedTraceRecord.retention_state` | [Owner record](#worker-envelopes-and-owner-record) and the [worker contract](contracts/question-worker.md#request-lifecycle-and-disposal), including current owner-only references, one terminal attempt, private-context release and irreversible idle expiry. |
| `SuccessfulRunEvidence.classification`, `SuccessfulRunEvidence.revision`, `SuccessfulRunEvidence.working_tree`, `SuccessfulRunEvidence.case_id`, `SuccessfulRunEvidence.request_id`, `SuccessfulRunEvidence.trace_id`, `SuccessfulRunEvidence.trace_url`, `SuccessfulRunEvidence.destination`, `SuccessfulRunEvidence.execution_time`, `SuccessfulRunEvidence.inspection_time`, `SuccessfulRunEvidence.answer_status`, `SuccessfulRunEvidence.citations`, `SuccessfulRunEvidence.observation_coverage`, `SuccessfulRunEvidence.retained_evidence`, `SuccessfulRunEvidence.scope_and_limitations`, `SuccessfulRunEvidence.blockers`, `SuccessfulRunEvidence.approvals`, `SuccessfulRunEvidence.persistence_status`, `SuccessfulRunEvidence.coverage_status` | [Successful-run evidence](#successful-run-evidence) and its [artifact fields](contracts/successful-run-evidence.md#required-artifact-fields), including independent persistence, qualifying coverage, all applicable approvals and mutually exclusive classification precedence. |
