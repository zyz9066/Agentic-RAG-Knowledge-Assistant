# Owned Question Worker Trace Contract

## Ownership and integration

Preserve `QuestionJobRegistry`, `multiprocessing` spawn, one active job per
application session, request correlation, 300-second default deadline and
explicit submit/poll/cancel behavior. Keep existing generic deterministic
worker call sites usable.

The question submission path adds optional owner trace context to the registry.
When present, the prepared question runner accepts a typed trace reporter and
owner-created trace identity through `_worker_entry`. Generic workers without
that context keep their existing callable behavior; do not inject unexpected
kwargs into them. `run_question_request` can still collect a local record when
called directly without a registry/reporter.

Owner trace context references the cached permission manager, sink, current
route/scope identity and optional local evaluation verifier. It is not sent to
the child, persisted, or placed in trace attributes. Workers have no question
dispatch authority. This preserves the owner's valid process-lifetime local
confirmation instead of reconstructing it in a spawned process.

## Pipe messages

Use the existing pipe with a discriminated versioned envelope:

| Kind | Payload |
|---|---|
| `trace_update` | Request/trace/root IDs, sequence, safe entered/completed observation delta |
| `trace_loss` | Correlation/sequence plus controlled reason for unavailable detail |
| `terminal` | Correlation and existing local `AnswerOutcome`, final safe tree and optional explicitly confirmed evaluation candidates |

Trace updates exclude question, prompt, answer, document text, source mappings,
actual identifiers, config/credentials and raw exception strings. Terminal
answer data remains the existing local answer channel, not trace progress or
authorization. Exceptional candidates contain only selected expected bundled
sources and local provenance stamps after worker verification; the owner
rechecks them before export.

Max trace envelope: 64 KiB; max retained observations: 256; max trace updates:
1,024. Validate before sending and receiving. Message order is strictly increasing
within one request. Duplicate/stale updates cannot overwrite newer state.
Wrong request/trace/root IDs, invalid parent structures, unsupported versions
or size/count overflow produce a safe trace diagnostic and mark detail
incomplete; do not serialize offending data or replace a valid terminal answer.

Send only boundary updates, not token streams. Owner drains ready messages on
every poll and immediately before failure finalization. Keep work bounded;
message backpressure remains subject to the existing worker deadline.

## Normal sequence

1. Owner accepts submission, creates fixed root/span identity and records actual
   request-lifecycle start before spawn.
2. Worker enters the same logical root, reports actual step/task/call boundaries
   and runs unchanged retrieval, drafting, verification and freshness logic.
3. Worker sends one terminal result. Owner merges its validated trace, records
   actual owner finalization/outcome and retains the result.
4. Owner dispatches once with current permission, expanded scope and, if
   applicable, a local `EvaluationSourceVerifier` snapshot. The verifier uses
   already prepared local tokenizer/model configuration; no downloads or model
   generation in trace finalization. If unavailable, strip exceptional fields
   and report safely rather than trust child eligibility.
5. Export warning is attached separately. Polling/reruns return the retained
   answer and, while eligible, a transient content-free owner trace view.
   UI answer copies do not retain trace trees/exceptional payloads/warnings;
   tracing views disappear on disposal without losing the answer.

## Request lifecycle and disposal

The registry adds small owner-only interfaces to note explicit user activity,
retrieve an eligible trace view, dispose a completed request's tracing state,
drive deadline maintenance and close/join maintenance. These are local Python
interfaces, not HTTP endpoints or another queue/export service.

At acceptance, sample the owner monotonic clock. Explicit widget callbacks may
refresh that request's activity/deadline; polling, worker updates, scheduled
reruns and initial rendering may not. Expire first when activity arrives at or
after the old deadline: it cannot revive that request or enable dispatch.
Never accept a client-supplied activity timestamp.

After finalization and the one-time export disposition, release private source
mappings, exceptional candidates/payload, per-request consent and request-owned
permission/verifier references in `finally`, including disabled/failed export.
Keep shared process/destination approval unchanged.
Remove request-specific eligibility callbacks from any retained sink; release
references rather than closing shared model or permission resources.
Retain only a content-free terminal trace/status/warning view and minimal
attempt state until clearing or
replacement of the completed result, known session disposal, process exit or
1,800 idle seconds, whichever occurs first. Already-expired terminal records
are released immediately after the export decision.

One process-owned, lazily started maintenance path handles worker readiness,
existing 300-second deadlines and expiry with bounded waits even with no UI
polls. Serialize terminal ownership with existing registry/request locking;
claim dispatch once before transport, without holding a global registry lock
across another request's network dispatch. It is not an SDK background exporter
and performs no retries, delivery inspection or model calls.
Use ASGI lifespan shutdown plus process-exit fallback to stop/join it and release
request resources. Maintenance never reads/writes Streamlit session state.

Preserve terminal answer retention and active-job ownership. Idle expiry alone
does not cancel a still-valid active request; existing limits/failure handling
remain in force. A known disposal prevents subsequent terminal trace retention.
Missing/expired trace lookup is not an application workflow failure and cannot
resubmit a job. No cache/session-state/answer copy may retain tracing-only data
past disposal. Direct application/evaluation callers use the same local
terminal owner/disposal boundary and do not accumulate richer trace copies.

## Crash, timeout and forced stop

Before terminating, drain already available messages. Use existing registry
termination/join/close handling and safe application error codes. Preserve the
owner root ID/start, received completed observations and actual termination/
finalization timing. Add a real terminal failure outcome observation.

Entered steps without a received completion remain incomplete. Their actual
ends, outputs and usage are unavailable. If there were no updates, retain the
minimal owner lifecycle/failure record; do not infer retrieval or generations.
Document lost detail without guessing how many model calls were made.

If a terminal result already won collection, late process-exit/cancel signals
cannot create a second terminal record. Registry locking and request identity
serialize the decision. Failure finalization consults current permission; an
old submission-time grant never authorizes export after revocation.

## Exactly one root and transport ambiguity

No streaming/partial question export is planned. Only the owner attempts
terminal dispatch. Record the attempt before transport so an accepted but
unacknowledged send is not retried by subsequent polling.

Every serialized observation retains its original IDs, including a partial
ingestion response. A later failure cannot allocate another root or claim
delivered observations were recalled. The local record remains failed or
unconfirmed as appropriate; only independent evaluator inspection can establish
destination persistence.

## Regression requirements

Test successful terminal collection, duplicate/stale/wrong-request envelopes,
empty/no-update crashes, crash after entry and after a completed generation,
timeout/cancel, revocation during work, owner-local confirmation, routing changes,
terminal-versus-exit races, and bounded overflow. Assert exact retained identity,
safe unavailable fields, one terminal attempt and no raw trace-progress content.
Test private release on success, failure, cancellation and disabled export;
1,799/1,800-second retention boundaries; explicit versus automatic activity;
late callbacks; abandoned sessions with no polling; shutdown; shared approvals;
answer copies without lingering tracing data; and no replay after disposal.
Preserve overlap rejection, active-job ownership, blank-question clearing,
stale-fragment rejection, runtime lifecycle and original error guidance.
