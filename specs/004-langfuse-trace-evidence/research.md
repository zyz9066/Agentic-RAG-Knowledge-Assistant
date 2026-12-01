# Feature 004 Research

**Date**: 2026-11-29 | **Context revision**: `598dc617653d37b321d79baa820104b42e792b9d`

Research inspections were read-only; this artifact records planning decisions.
No service was started, client dispatched,
model invoked, dependency installed/upgraded, credential read, or live evidence
generated. Public documentation and the installed pinned packages were inspected.

## 1. Historical execution timestamps and exporter transport

**Decision**: Retain `LangfuseTraceSink` and its permission/diagnostic boundary,
but serialize authorized historical question observations through Langfuse's
documented native OTLP/HTTP endpoint. Use public OTel `ReadableSpan`,
`SpanContext`, and `encode_spans` APIs with fixed recorded timestamps and IDs.
Do not create live SDK context-manager observations during later export.

**Installed receipts**:

- Langfuse is 5.2.0. `start_observation` and
  `start_as_current_observation` accept `trace_context`, type, model and usage,
  but no execution `start_time`. `completion_start_time` is not a substitute.
- Public `LangfuseSpan.end(end_time=...)` accepts epoch nanoseconds, but that
  alone cannot repair an observation started during export.
- `opentelemetry-sdk` and OTLP HTTP exporter are both 1.45.2.
  `ReadableSpan` accepts explicit `context`, `parent`, `start_time`, `end_time`,
  `attributes`, `resource`, `instrumentation_scope`, and `status`.
  `encode_spans` returns an `ExportTraceServiceRequest`.
- An in-memory probe encoded a root and generation whose timestamps were
  historical. It asserted an empty root parent, the child's exact root span ID,
  and exact nanosecond start/end equality in the encoded protobuf. It used no
  client, exporter dispatch, global provider, or network.
- Installed Langfuse `resource_manager.py` configures REST API clients using
  `httpx_client`, but configures `LangfuseSpanProcessor` separately. Assuming
  that the existing supplied httpx client also governs SDK OTLP transport is
  unsafe. Its resource manager also caches instances by public key; avoid
  introducing shared global client/routing state into question dispatch.

**Rationale**: Deferred consent checks, worker fallback, historical timing and
transport ownership are easier to enforce over immutable local records. Native
Langfuse ingestion is supported and does not require a second tracing system.

**Alternatives considered**:

- High-level SDK context managers at export time: incorrect execution timeline.
- Live SDK spans during execution: automatic queues/threads complicate revocation
  and crash ownership; no need to expose application data to SDK instrumentation.
- Private SDK tracer access or mutation of span timestamps: unnecessary private
  API coupling.
- Legacy `api.ingestion`/v2 trace APIs: removed in SDK v5; not a viable solution.
- A new collector service or dependency upgrade: unnecessary.

**Protocol decision**: POST protobuf to the configured destination plus
`/api/public/otel/v1/traces`; `Content-Type: application/x-protobuf`,
Basic authentication using environment-supplied project keys, and
`x-langfuse-ingestion-version: 4`. Use the existing permission manager's bounded,
proxy-disabled, redirect-disabled transport. Check response status and any OTLP
partial-success rejection without exporting response bodies. Transport acceptance
remains `unconfirmed`, not destination persistence.

Only allowlisted resource/scope attributes are serialized; do not use default
resource detection that adds hostnames, process arguments or environment values.
No exception events, baggage, user IDs, public-trace flags or media upload.
Source arrays and usage dictionaries use explicit JSON encoding with documented
`langfuse.observation.metadata.*` and `usage_details` attributes.

**Sources**:
[SDK reference](https://python.reference.langfuse.com/langfuse),
[v5 migration](https://langfuse.com/docs/observability/sdk/upgrade-path/python-v4-to-v5),
[native OTLP and attribute mappings](https://langfuse.com/integrations/native/opentelemetry),
[OTel trace API](https://opentelemetry-python.readthedocs.io/en/latest/sdk/trace.html),
[instrumentation](https://langfuse.com/docs/observability/sdk/instrumentation),
[filtering/masking](https://langfuse.com/docs/observability/sdk/advanced-features),
and [trace best practices](https://langfuse.com/docs/observability/best-practices).
Installed receipts: `.venv/Lib/site-packages/langfuse/_client/client.py`,
`span.py`, `resource_manager.py`, and OTel signatures/protobuf probe.

The best-practices guidance supports one self-contained request per trace,
controlled types, nesting and one generation per invocation. Its suggestions
to capture raw reasoning/prompts/results are intentionally not adopted: this
feature's explicit content exclusions and consent rules take precedence.

## 2. Actual calls, conversion and usage attribution

**Decision**: Instrument the existing `LocalOllamaLLM.call` around each entered
`POST /api/chat` attempt. Start after input/tool validation and model inventory
checks; GET inventory checks are not generations. Record failed entered attempts
but never a call that was skipped or rejected before this boundary.

The outer existing Crew task scope supplies parent and controlled role even
when conversion calls omit `from_task`/`from_agent`. Explicit call ordinals capture
every retry/conversion call. Do not inspect raw prompts to guess purpose; mark
purpose unknown unless explicitly supplied by the call path.

**Installed receipts**:

- `call` already accepts messages, tools, callbacks, functions, `from_task`,
  `from_agent`, `response_model`, and extra kwargs; `acall` delegates to it.
- Installed `Converter.to_pydantic` calls its injected `llm.call` and recursively
  retries on conversion errors. This adapter's `supports_function_calling` is
  false, so its task converter uses the text-call path. The task scope must
  outlive the complete Crew execution, including conversions.
- `Agent` has `max_iter`, `max_execution_time`, `max_tokens`, `llm`; `Task`
  has `output_pydantic`, `guardrail_max_retries`; `Crew` has `tracing`, `memory`,
  and `cache`. Keep existing configured values.
- Current adapter clears `last_usage` at entry, but defaults absent/invalid
  provider counts to zero and records usage after structured parsing. This can
  hide unavailable counts and lose measured usage on malformed output.
  Capture validated per-response counts before parsing; change only directly
  dependent usage/event bookkeeping consistently.

**Rationale**: Crew lifetime totals and last-call snapshots are not per-call
evidence. A shared LLM can duplicate cumulative totals across agents or crews.
Local per-response measurements avoid this and cover conversion calls.

**Usage policy**: Each count has provider/estimate/unavailable origin. Accept
finite non-negative integer provider counts, excluding bool. Sum a total only
when both components are available. Keep measured zero; omit unknown fields.
Do not add a new tokenizer or estimator. If a supported substitute provides an
estimate, identify its method/units and keep it out of provider-measured totals.
Do not infer a monetary cost for local inference.

**Alternatives considered**: CrewOutput token totals, copying `last_usage` to
both tasks, global LLM event listeners and automatic CrewAI/Langfuse integrations
were rejected for cumulative counting, incomplete attribution, or content
capture risk. Keep Crew tracing/telemetry disabled and existing task limits.

**Sources**:
[CrewAI 1.15.45 LLM documentation](https://docs.crewai.com/v1.15.45/en/concepts/llms),
installed `crewai.utilities.converter.Converter.to_pydantic`,
`app/local_model.py`, `app/question_workflow.py`, and
`check-crewai-api` version-specific receipts. Local field/signature inspections
are authoritative for the pinned environment.

## 3. Permission renewal and process ownership

**Decision**: Version metadata disclosure separately from destination grants.
Missing version metadata means legacy scope, never expanded scope. External
renewal is persisted for the exact destination; local renewal stays in the
cached owner's process-lifetime confirmation, bound to the current route epoch.
Both still require current destination permission.

No legacy-only question export is planned: retain local question records but
withhold question dispatch until expanded approval. Show this accurately.
Unchanged Feature 001 operations continue under their existing permissions.
Per-request evaluation-content consent is separate and must be renewed for
the expanded retrieved/cited identifier fields, not inferred from a previous
request, selected case, rerun, or metadata approval.

**Rationale**: `TracePermissionManager` currently stores only destination grants
and route epochs; local confirmation is an in-memory object on a particular
manager. A newly constructed manager in a spawned worker does not inherit the
UI owner's valid local confirmation. Owner-side dispatch preserves that
boundary without copying local approval into durable state or granting workers
standing permission.

**Transition rules**: Revoke/remove scope approval with destination permission;
routing changes invalidate local confirmation and in-flight route identity.
Re-granting does not replay old unsent records. Dispatch stays serialized with
revocation through the existing database locking contract and current peer
validation. No send outside that boundary.

**Accepted recovery decision**: Supporting schema/approval updates are
all-or-nothing. Keep the last valid grants after an interrupted/failed change;
use them only after current destination/route/scope validation. Validation
failure/unavailability disables affected export and surfaces safe guidance.
Do not infer consent, auto-upgrade legacy scope or retry approval changes.

**Transaction receipts and compatibility**: The current manager initializes
tables with `executescript`, opens `sqlite3.connect(..., timeout=30)`, and uses
explicit `BEGIN IMMEDIATE`/commit/rollback for permission changes/dispatch.
For additive scope initialization and updates, execute individual DDL/DML
statements after an explicit begin on that existing connection mode. Python
3.11-3.13 legacy transaction control supports this; an already open explicit
transaction prevents a second implicit DML begin. `executescript` can commit
pending transactions in this mode, so it must not split the atomic unit.
DDL and the scope update commit together. Close/rollback error paths explicitly;
`in_transaction` is available throughout the supported range.

Preserve the existing 30-second SQLite busy wait and serialized dispatch
contract; no new retry loop, WAL switch or Python-3.12-only `autocommit=`
argument is required. Permission-update transactions are short. The existing
dispatch lock intentionally spans bounded transport to preserve revocation
guarantees; generic advice to release it before sending is not applicable here.
Use an additive scope table, not a repurposed knowledge-store schema version.
Publish local approval only after its supporting commit and revalidate its epoch.

**Recovery alternatives considered**: Disabling every validated legacy grant
after interruption is unnecessarily disruptive; destructive recreation risks
permission loss; migration-based grant upgrades invent consent. A broad
transaction-mode change or automatic retry is not needed.

**Alternatives considered**: Auto-upgrade on schema migration, persistent local
approval, approval tokens in arbitrary worker messages, or offering a second
legacy question exporter would add risk or unnecessary complexity.

**Sources**: `app/observability.py:345-535`, `app/ui.py:73-169`,
Feature 004 FR-002/016 and accepted renewal clarification; Feature 001 dispatch
and route-epoch contract.
Official sources:
[Python 3.11 transactions](https://docs.python.org/3.11/library/sqlite3.html#transaction-control),
[Python 3.12 transactions](https://docs.python.org/3.12/library/sqlite3.html#transaction-control),
[Python 3.13 sqlite3](https://docs.python.org/3.13/library/sqlite3.html),
[SQLite transactions](https://www.sqlite.org/lang_transaction.html).
A bounded public-documentation researcher verified the version differences;
no claim that all six runtime/OS jobs were executed is made.

## 4. Worker loss and exactly one logical root

**Decision**: Preserve spawn, registry ownership and the existing pipe. The
owner creates request/root identity and a lifecycle start stamp before launch;
the question runner receives that identity and reports bounded content-free
updates at step entry/exit and actual call completion. The terminal outcome
remains a separate message carrying existing answer data locally.

The owner merges validated sequence-numbered updates, accepts one terminal
outcome, finalizes locally, and dispatches at most once. Polling and reruns
must not repeat dispatch. On timeout/crash/cancel, keep observed completed
steps, entered-but-unfinished steps, safe failure category and owner-measured
terminal timing. Unknown end/call usage stays unavailable. Do not infer
successful model completion from a process exit.

**Rationale**: Current terminal-only IPC loses the whole child trace on forced
termination. The owner can retain minimal timing/identity even if no child
update arrives. It can also use the UI's current local confirmation.

**Limits**: Bound each trace envelope to 64 KiB, the retained tree to 256
observations and updates to 1,024 per request. These bounds exceed current
task/call budgets; test overflow safely. Owner drains available messages on
each poll and before fallback. No continuous token streaming; progress can
backpressure only within the existing worker deadline. If trace updates cannot
be retained, report incomplete instrumentation without turning it into a
successful trace or changing a valid answer. Retain no durable journal.

**Partial-export rule**: This design defers export until terminal finalization,
so normal execution never needs a second partial root. Fixed trace/span IDs and
a local attempt marker prevent owner re-dispatch on reruns or ambiguous transport
failures. If partial ingestion occurs, those IDs still identify the one logical
root; no repair/retry with a new root. Transport acceptance never establishes
persistence; application export and evaluator classification remain separate.

**Alternatives considered**: Terminal-only messages fail FR-005; child dispatch
plus owner fallback creates competing ownership; persistent queues or per-token
events are unnecessary.

**Sources**: `app/question_jobs.py`, its unit tests, `app/ui.py`, accepted
worker-loss clarification. [Worker contract](contracts/question-worker.md).

## 5. Source roles and evaluation eligibility

**Decision**: Assign random opaque references within each trace to the complete
retrieved context. Retain ranks and available cosine scores; reuse references
for final, freshness-checked citations and multiple claims. Private mappings
contain original retrieval stamps but never enter ordinary export or progress.

For evaluation identifiers, require matching case/question, new per-request
field consent and selected-case expected-source restrictions. Independently
verify each candidate's entire ordered bundled document/chunks, embedding model
and dimension, plus its retrieval document/revision/digest/chunk stamp. Recheck
inside the existing dispatch snapshot. A source replaced and later restored
must not inherit eligibility solely from its current familiar filename.

Return an explicit verified subset and safe limitation category rather than
silently treating a boolean failure as success. A failed candidate's identifiers
are omitted; other candidates still require their own full verification.
Unrelated sources retain only opaque references. A matching confirmed question
may be exported even if no identifying source passes, with a safe limitation.
Invalid request consent or destination permission exports no exceptional fields.

**Rationale**: The current all-or-nothing cited-only payload cannot represent
retrieved-versus-cited roles or explain safe per-source omission. The narrow
contract update changes the projection, not the requirements for source trust.

**Alternatives considered**: Filename matching, trusting child eligibility at
dispatch, stable hashes as exported refs, or copying all retrieved identifiers
would expose unrelated/private content.

**Sources**: `app/evaluation.py:124-190`, `app/question_jobs.py:235-268`,
Feature 002 evaluation contract, Feature 004 FR-009-014/025.

## 6. Local deployment and successful-run evidence

**Decision**: Document the official single-machine Docker Compose deployment
as a separately authorized operator procedure, outside this app repository.
Pin the server release/compose revision and record image identities. SDK v5
requires self-hosted Langfuse >=4.59.0; do not use a v3 quickstart.

Official documentation uses Git, Docker/Compose, a POSIX shell and `openssl`;
Windows operators can use WSL or Git Bash. The documented VM sizing is 4 cores,
16 GiB RAM and 100 GiB storage, not a separately verified local minimum.
Current Compose includes web, worker, gateway, ClickHouse, MinIO, Redis and
Postgres. Replace every `CHANGEME` secret before first startup; keep all
credentials in operator-owned environment files.

Stock web/MinIO/gateway published ports are not all loopback-only. Before
startup, bind every host-published mapping to `127.0.0.1`, inspect the effective
Compose configuration locally without retaining secrets, disable optional
outbound telemetry, and verify no forwarding/proxy/tunnel. No host-firewall
assumption replaces port binding. Image downloads need separate permission.
Document operator health checks, local signup/project-key setup, startup,
inspection and nondestructive shutdown.

Use `orchard-hives` through the existing application after approval. The question
and expected cited answer are original bundled non-sensitive evaluation content.
An evaluator independently finds the actual destination trace and retains a
sanitized screenshot or summary. Record both execution and inspection times,
actual trace/request identity, scope, citations, revision/working-tree identity
and limitations. Do not create user/session identifiers for trace discovery.

**Alternatives considered**: Cloud access by default, floating Compose releases,
default secrets, SDK flush as evidence, automatic app polling, and synthetic
screenshots were rejected. A retained evidence template is not itself live proof.

**Sources**:
[official Compose deployment](https://langfuse.com/self-hosting/deployment/docker-compose),
[official Compose source](https://raw.githubusercontent.com/langfuse/langfuse/main/docker-compose.yml),
[version compatibility](https://langfuse.com/self-hosting/upgrade/versioning),
[project initialization](https://langfuse.com/self-hosting/administration/headless-initialization),
[trace IDs](https://langfuse.com/docs/observability/features/trace-ids-and-distributed-tracing).
This thread was delegated to a read-only public-documentation researcher.

**Remaining verification, not design unknowns**: Docker availability, exact
operator-selected release/image digests, loopback port/media behavior of that
release, actual UI labels, model readiness, trace persistence, and safe evidence
retention must be verified later under explicit approval. None is asserted here.

## 7. Request lifecycle, explicit activity and abandoned sessions

**Decision**: Release tracing-only private mappings, evaluation candidates/payload,
request content consent and request-owned permission/verifier references after
terminal finalization/export disposition, including disabled/failed export.
Shared destination approval and existing answers/citations keep their lifecycle.
Retain only content-free terminal tracing views and minimal attempt state until
the earliest result clearing/replacement, known session disposal, process exit
or 1,800 idle seconds. Start at acceptance; only explicit user interaction resets
the monotonic deadline. Polls, scheduled reruns and worker updates do not.
Expire before handling a late activity event; never revive or replay a request.

**Implementation boundary**: Keep one lazy process-owned maintenance path in
the existing registry for worker readiness, current execution deadlines and
trace disposal, with bounded waits. UI callbacks report explicit activity;
maintenance does not access `st.session_state`. Hook closure/join into the
existing `st.App` lifespan, with process-exit fallback for direct entry points.
Do not infer a private Streamlit session-disconnect API: use explicit known
disposal and the inactivity bound for abandoned sessions.
Keep trace trees, warnings and exceptional payloads out of retained UI answer
copies; render short-lived owner views. Direct evaluation callers share the
same terminal owner/disposal path rather than accumulate unexpiring snapshots.

**Rationale**: The current registry collects only on submit/poll and the UI
fragment stops after completion. A cache TTL or another UI poll cannot guarantee
disposal when a browser disappears. Copied immutable `AnswerOutcome.trace_record`
objects could otherwise outlive owner cleanup.
Installed Streamlit 1.67.0 documents callbacks before reruns, timed fragments,
access-driven cache refresh and public process-level lifespan hooks.

**Alternatives considered**: Browser-poll activity would defeat the accepted
idle rule; cache TTL alone is access-driven; purging answers or global cached
permission managers changes unrelated UX/consent; a durable cleanup queue is
unnecessary. A per-request background exporter would compete with owner dispatch.
The registry maintenance path is not an SDK telemetry queue.

**Verification**: Inject clocks/maintenance driving and test 1,799/1,800 seconds,
explicit activity, routine polling, late callbacks, no-poll abandonment,
cancel/failure/disabled-export release, shared grants, answer copies, shutdown
and no replay. Memory reference disposal is not secure erasure or recall.

**Sources**: `app/question_jobs.py:308-436`, `app/ui.py:210-365`,
`app/question_workflow.py:64-70`, `app/server.py:54-83`, accepted lifecycle
clarifications; installed Streamlit 1.67.0 bundled `session-state.md`,
`performance.md` and `server-asgi.md` references.
[Streamlit callbacks](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.session_state),
[fragments](https://docs.streamlit.io/develop/api-reference/execution-flow/st.fragment).

## 8. Qualification versus persistence and classification precedence

**Decision**: The separate evidence record includes approval attestations,
`persistence_status` and `coverage_status`; none is an application delivery
action. Matching authorized inspection establishes persistence for that run.
Full qualification additionally requires all approvals, actual supported cited
answer, every required executed observation/call with valid relationships,
timing/available metadata/source roles, and safe retained evidence.
Known missing/invalid required detail is definitive instrumentation failure;
truthfully unavailable provider usage is permitted and skipped calls stay absent.

Classify in order: all criteria established -> confirmed; otherwise definitive
answer/instrumentation failure -> failed even when other evidence is missing;
otherwise -> unverified. An unmatched/temporarily absent trace alone is
unverified, not proof of permanent nondelivery. A persisted trace can therefore
have a failed demonstration classification. Preserve safe failure causes
separately from missing-evidence blockers.

**Rationale**: A trace can persist yet lack required generations. Conversely,
an observed failed answer does not become merely unknown because inspection
was unavailable. Explicit fields prevent one status from conflating these facts.
The pure validator checks reported facts and attestations; it cannot establish
their authenticity or substitute synthetic fixtures for the authorized live run.

**Alternatives considered**: Confirming from a persisted root alone relaxes
accepted coverage; requiring provider usage even when unavailable invents a
measurement prerequisite; making missing evidence override known failure
obscures actual failure. Automatic inspection remains expressly excluded.

**Sources**: accepted clarifications and FR-017/019/021, SC-005/006;
[evidence contract](contracts/successful-run-evidence.md).
The [current Langfuse best-practices page](https://langfuse.com/docs/observability/best-practices)
was fetched again: controlled types, nesting and one generation per actual
invocation remain applicable, while raw thinking/input/output capture remains
excluded by the project privacy rules.

## 9. Completion gates and downstream readiness

**Decision**: Passing local offline checks is not remote matrix verification.
All required lint/type/test/lock checks and six Windows/Linux Python 3.11-3.13
CI outcomes must pass for the evaluated revision before feature-complete is
claimed. Pending/failed/unavailable CI remains a blocker; publication permission
is separate. Successful live evidence is also a separate required gate.

**Rationale**: The constitution requires aligned artifacts and CI verification.
Recording unavailability is honest reporting, not a success-shaped substitute.

**Alternatives considered**: Treating unavailable CI as passed or using one
local Python run to certify the matrix is unsupported. Running live tests
automatically or changing unrelated CI failures remains outside scope.

**Next boundary**: This command aligns planning artifacts only. Regenerate
tasks for the new canonical fields, request reviewer reassessment of the four
custom checklist markers, and rerun analysis before implementation.
No further author policy answers are needed for those four findings.
