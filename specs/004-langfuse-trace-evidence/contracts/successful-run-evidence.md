# Authorized Successful-Run Evidence Contract

This is an evaluator procedure and artifact schema, not a new application
delivery-check action. Planning and offline tests cannot authorize or satisfy it.

## Approval gates

Before execution, independently obtain:

1. Permission to prepare/start the selected local model and necessary services;
   image/model downloads, if needed, require separate permission.
2. Authorization of the exact Langfuse destination and renewed metadata fields;
   valid process-lifetime local confirmation or explicit external grant.
3. Current request-specific disclosure confirmation for the selected bundled
   evaluation question and eligible retrieved/cited identifier fields.
4. Permission for evaluator destination access/inspection.
5. Permission to retain the proposed contentful screenshot or sanitized summary
   and permitted answer/citation fields.

No credentials may enter chat, committed files, screenshots or evidence. No
automatic app inspection, polling, public trace sharing, judge model, report
skill invocation or final-submission packaging.

## Qualifying execution

Submit `orchard-hives` through the existing application using the original
bundled `orchard.txt` indexed with the configured local embedding model. Require
an actual supported cited answer, not only the expected answer from a fixture.
Confirm its citation provenance and final status in the app.

Inspect Langfuse separately as the authorized evaluator. Find the matching
trace using its actual trace ID, request metadata and execution time; verify
root/request identity, outcome, task/generation relationships, actual timing,
available usage and retrieved/cited roles. Confirm the specific trace is
persisted at that destination, not merely present in a local recorder or
displayed as queued by an SDK.

Qualification requires every required executed retrieval, drafting,
verification, freshness/outcome observation and actual model call, including
retries/conversions, with correct relationships, timing, available metadata
and retrieved/cited roles. Known lost/invalid required detail is a definitive
instrumentation failure even when this trace persisted. Genuinely unavailable
provider usage is permitted when marked truthfully; skipped steps stay absent.
Minimal interrupted failure traces satisfy failure observability, not this
successful-run gate.

Retain a sanitized screenshot OR exported summary containing evidence of that
inspection. If exact UI labels differ, inspect the actual interface rather than
inventing a navigation/filter label. Record the actual private trace URL if
available; a URL guess is insufficient. Never make the trace public.

## Required artifact fields

| Field | Evidence rule |
|---|---|
| `classification` | unverified / failed / confirmed |
| `approvals` | Safe attestations of every applicable model/service, destination/metadata, evaluation-field, inspection and retention approval; no names or credentials |
| `persistence_status` | unconfirmed / confirmed; confirmed only by authorized matching destination inspection |
| `coverage_status` | complete / incomplete / unverified; complete only with all required executed observations and valid relationships/metadata |
| `revision` | Exact Git commit evaluated |
| `working_tree` | clean, or sanitized changed-path inventory and patch identity; no code/secret dump required |
| `case_id` | Actual bundled selected case |
| `request_id` | Actual opaque application correlation |
| `trace_id` or `trace_url` | Actual identifier/URL observed at the destination |
| `destination` | Sanitized authorized service/project description or safe URL; no credentials/account personal data |
| `execution_time` | Actual UTC start/end and declared precision |
| `inspection_time` | UTC time of matching destination inspection |
| `answer_status` | Actual supported cited application outcome |
| `citations` | Only approved verified sample filename/chunk identifiers and roles |
| `observation_coverage` | Observed root, every executed required step/call, timing/nesting and retrieved/cited roles; distinguish skipped steps, genuinely unavailable usage and known lost/invalid detail |
| `retained_evidence` | Sanitized screenshot/summary location and what it proves |
| `scope_and_limitations` | That request/revision only; truthful unavailable usage and eventual-consistency limits; truncation/lost required detail prevents confirmed qualification |
| `blockers` | Safe missing-approval/service/correlation/retention reasons if not confirmed |

Approval attestations use only `model_run`, `service_operation`,
`destination_export`, `metadata_scope`, `evaluation_fields`, `inspection`
and `retention`, with `bool` or `None` (unknown) values. Missing/unknown is not
approval. The six mandatory run/export/
disclosure/inspection/retention gates must be established; service preparation,
startup or downloads additionally require their approval when performed.
For preexisting services, state that no such operation was performed rather
than claim an invented service-operation approval.

Do not include raw prompts/documents/exceptions, unapproved answer text,
credentials, unrelated traces, account details or stable document fingerprints.
If a screenshot cannot be safely sanitized, retain a permitted summary instead
or leave evidence unverified. A hand-written summary must distinguish actual
destination-observed fields from application-only context.
All applicable fields are required for confirmed qualification. Failed or
unverified records may omit unavailable identity/time/inspection fields;
never fabricate them to fit a successful artifact shape. No readiness/partial
artifact may be written without its applicable retention permission.

## Classification rules

Apply these mutually exclusive rules in order:

1. **Confirmed**: every applicable approval AND actual supported cited
   application success AND independently inspected matching persisted trace
   AND complete qualifying coverage AND safely retained permitted evidence
   with required identity/time/scope.
2. Otherwise **Failed**: definitive evidence shows a nonqualifying answer or
   instrumentation failure, including known lost/invalid required observations,
   even if inspection/correlation/retention evidence is also missing.
3. Otherwise **Unverified**: approvals/readiness/evidence are missing or
   inconclusive. An unmatched or temporarily absent trace alone is unverified,
   not proof of permanent nondelivery.

Keep safe observed failure causes separate from missing-evidence blockers.
`persistence_status=confirmed` does not force `classification=confirmed`:
a persisted trace with known missing required calls has incomplete coverage
and failed qualification. Truthfully unavailable provider usage alone does not.

The app remains `unconfirmed` after export even if this separate artifact is
confirmed. A local operation ID, recording fixture, accepted HTTP response,
SDK flush, expected answer or fabricated trace URL cannot upgrade classification.

## Offline verification

Use deterministic local evidence objects to test the classification rules:
matching cited run plus inspected trace; missing trace/retention; mismatched
request/revision/destination; failed or abstained answer; flush-only success.
Include observed failure plus missing inspection/retention, unmatched trace
without definitive failure, confirmed persistence plus lost required calls,
and complete coverage with unavailable provider usage. The pure validator checks
supplied facts and approval attestations, not live authenticity; it cannot
authorize services or establish real delivery from a synthetic object.
Label all such objects synthetic test fixtures; never register them as live
demonstration evidence. No new external evidence API is required.
