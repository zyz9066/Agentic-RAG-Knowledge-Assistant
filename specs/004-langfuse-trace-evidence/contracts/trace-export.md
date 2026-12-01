# Question Trace, Permission and Export Contract

Extends the existing observability interfaces and Feature 002 contract.
It creates no public tracing API or generic framework-event collector.

## Collection interface

`WorkflowTracer.operation` accepts the existing request identity and an optional
owner-created trace/root identity. `TraceOperation.step` returns a scoped
observation whose children inherit its ID. Add a task/generation scope using
the same collector, not a second event bus.

Capture entry before execution and completion in `finally`, with safe error
categories. The root terminal classification is set from the final
freshness-checked `AnswerOutcome`, independent of exporter success.
Collection can function with no sink and must remain non-durable.

Only the local Ollama chat-attempt boundary creates a generation. Inventory,
input rejection, deterministic filtering and absent verifier calls cannot do so.
Per-call usage is captured from that response, not model lifetime totals.

## Permission and disclosure

Updated UI disclosure must enumerate:

- request/root/parent relationships, task and agent roles;
- actual timing and status, with precision/unknown/termination-bound limitations;
- sanitized model identity, per-call provider usage and labeled estimates;
- message/size/structured-output/claim metadata;
- opaque ranked retrieved references and final-cited relationships.

It must also reiterate all excluded content and separate evaluation fields.
Existing destination approval alone is not sufficient for expanded question
metadata. Require an affirmative, destination-bound scope renewal. No legacy
question-export mode is implemented; show renewal required, retain local
records and export no question trace until renewal. Unchanged Feature 001
permissions/field allowlists remain intact.

Supporting schema and stored approval updates are additive and all-or-nothing.
Use explicit transactions and individually executed schema statements; never
implicitly commit part of an approval through `executescript`. Commit all
required destination/version/epoch changes together before exposing new
approval. Roll back failures and retain the last valid state. Recovery may use
prior grants only after current validation; inability to validate disables
affected export with a safe warning. Never infer consent, upgrade legacy scope
or retry a failed authorization change automatically.

Local renewal does not outlive the existing process confirmation. External
renewal does not authorize another destination or request content. Route changes
invalidate in-flight destination identity; revoke removes permission and scope.
Previously sent data is not recalled. Never replay unsent records on re-grant.

Evaluation disclosure shows the exact selected non-sensitive question and the
permitted expected-source identifiers/roles. It explains that actual retrieved
and cited subsets are determined by execution and full verification; unrelated
identifiers are never included. A separate current per-request affirmation
must cover `evaluation-fields-v2`. Reset it for each new submission and changes
to question/case/destination. A rerun is neither renewal nor resubmission.
Discard request-owned content consent and exceptional candidates/payload after
terminal export disposition, not the shared destination grant. Content-free
local views obey the [worker lifecycle](question-worker.md#request-lifecycle-and-disposal);
do not retain them in cached/UI answer objects beyond owner disposal.

## Sanitization and source eligibility

Rebuild an export payload from typed allowlisted fields. Reject malformed
identity/tree/timing structures with a safe instrumentation diagnostic.
Do not serialize arbitrary objects, `repr`, exception strings, Crew events,
tool state, HTTP bodies, environmental resources or worker configuration.

Ordinary fields exclude raw Q/A, document text, filenames, paths, actual source
IDs, persistent content hashes, vectors, credentials and unnecessary personal
data. Opaque refs are random and trace-local. Source rank/score is available for
every retrieved item, not only final citations.

At dispatch, validate current authorization/route/scope and per-request
evaluation confirmation. Under the existing knowledge snapshot, verify each
candidate's full bundled document/chunk ordering, pages, embedding configuration
and original retrieval revision/document/digest/chunk stamp. Selected-case
expected sources remain the only possible named sources.

Return a verified projection with distinct retrieved/cited roles and safe
omission diagnostics. Failed source verification omits that source's identifying
fields; it does not silently drop verification or change the answer. Invalid
request content consent exports no evaluation fields. Invalid destination/scope
permits no question dispatch. Never export raw document text even in evaluation.

## Export interface and wire mapping

Keep `TraceSink.export(record)` and `LangfuseTraceSink`; replace only its internal
serialization/transport as needed. `RecordingTraceSink` demonstrates local
recording, not delivery: question tests must not interpret its historical
`confirmed` return as destination evidence.

Encode historical `ReadableSpan` snapshots using public OTel APIs. Root
trace ID and span ID are fixed; root parent is absent; child parent IDs match the
recorded tree. Preserve explicit epoch-nanosecond timestamps. Do not run
export-time context managers to impersonate execution.

| Local field | Langfuse OTLP representation |
|---|---|
| controlled type | `langfuse.observation.type`: chain/retriever/agent/span/generation |
| name / parent / time | Native span name, parent ID, start/end timestamps |
| safe status | Native status plus controlled observation level/status category |
| model identity | `langfuse.observation.model.name` on generation |
| provider token counts | JSON `langfuse.observation.usage_details`, once per generation |
| metadata | Explicit JSON/scalar `langfuse.observation.metadata.*` allowlist |
| request correlation | Root safe input plus `langfuse.trace.metadata.operation_id` on observations |
| terminal outcome | Root safe output `outcome`, separately from operation/export status |
| evaluation exception | Root safe input includes only confirmed question and verified retrieved/cited identifiers |

Estimated usage is labeled metadata, not measured native usage. Missing model,
usage, score or output is omitted. No guessed cost or completion-start timestamp.
No public-trace flag, user/session personal identifier or raw exception event.
Feature 001 compatibility projection retains its previous field allowlist.

Inside the permission manager's serialized dispatch boundary, use its HTTP
client with `trust_env=False`, redirects disabled and bounded timeout.
For local destinations preserve literal-loopback and peer checks plus operator
attestation about the complete delivery path. Authentication is supplied only
in transport headers from environment configuration, never metadata/logs.

POST to the authorized base URL plus `/api/public/otel/v1/traces`, using
protobuf content type, Basic project-key authentication and
`x-langfuse-ingestion-version: 4`. Validate HTTP success and OTLP partial-success
rejections; surface safe categories without exporting server error text.
No automatic retry, SDK exporter or separate export queue, alternate endpoint, default cloud URL,
destination inspection or acknowledgement polling.

## Result and failure semantics

- No config/credentials: unavailable; no unauthorized dispatch.
- No current permission/scope: disabled, with explicit renewal guidance where
  applicable.
- Encoding, transport, HTTP or partial-ingestion rejection: failed, safe separate
  trace warning; original answer/failure unchanged.
- Accepted send: unconfirmed. SDK queue/flush or a 2xx response is not confirmed
  persistence.

Only the registry owner finalizes/exports question traces. Repeated polling
returns the same result without dispatching again. On ambiguous ingestion,
retain the attempt state and fixed IDs; do not create a replacement root.

## Deterministic acceptance

Decode actual serialized OTLP in offline tests: compare exact timestamps,
trace/span/parent IDs, types and per-generation usage; scan every attribute,
resource and input/output for sensitive sentinels. Assert zero transport calls
without permission/renewal and after revocation/route change. Verify source
replacement, unrelated same-name candidates, repeated citations, retries,
unavailable/zero/estimated counts and export-failure isolation.
Inject failures between additive schema/approval writes and at commit; verify
rollback, preserved validated prior grants, unavailable-state fail-closed
behavior and sanitized recovery guidance. Retention/activity bookkeeping is
owner-local and excluded from every serialized attribute.
