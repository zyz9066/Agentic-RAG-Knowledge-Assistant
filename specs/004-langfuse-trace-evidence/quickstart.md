# Feature 004 Validation and Authorized Demonstration Guide

**Planning status**: feature not implemented; no live demonstration verified.
This guide describes future verification. Commands are operator instructions,
not permission to execute services, downloads or model calls during planning.

## 1. Offline prerequisites and checks

Use Python 3.11-3.13, `uv`, and the repository's locked environment. Restoring
dependencies may need network access; obtain it separately in a clean environment.
Once dependencies are installed, the instrumentation tests need no credentials,
model caches, downloads, containers or services.

From repository root on Windows:

```powershell
uv sync --locked --all-groups
.\.venv\Scripts\python.exe -m pytest tests\unit\test_observability.py tests\unit\test_question_observability.py tests\unit\test_local_model.py tests\unit\test_question_workflow.py tests\unit\test_question_jobs.py tests\unit\test_feature_002_evaluation.py tests\unit\test_server.py tests\integration\test_trace_permission.py tests\integration\test_question_ui.py tests\integration\test_question_storage.py tests\integration\test_upload_ui.py
.\.venv\Scripts\python.exe -m ruff check app tests scripts
.\.venv\Scripts\python.exe -m ruff format --check app tests scripts
.\.venv\Scripts\python.exe -m pyright --pythonpath .\.venv\Scripts\python.exe
```

Expected after implementation: deterministic tree/OTLP timing, all actual calls,
per-response usage, opaque source-role coverage, renewal/revocation, changed
sources, worker failure and export isolation pass. Add focused cases to these
existing files. For transport tests register the actual bound
`("127.0.0.1", port)` in `allowed_loopback_endpoints`; do not loosen the guard
or assume Linux ephemeral ports exceed 49152.

Exercise injected approval/migration failures, preserved validated grants,
and unavailable validation disabling export. With fake clocks, check trace
retention immediately before and at 1,800 idle seconds, explicit activity,
automatic polling, late activity after expiry, abandoned sessions without
polling, terminal private cleanup and shutdown. No 30-minute sleep or
Langfuse/model access is needed. Preserve answers/shared approval after cleanup
and prove that expired requests cannot replay.

Then run the existing full offline suite and locked CI commands:

```powershell
uv lock --check
uv run --locked pytest
```

The CI matrix is Windows/Linux x Python 3.11/3.12/3.13. Confirm actual job
results; a local pass is not a remote matrix pass. Linux operators use the
equivalent existing `uv run --locked` commands. Live marked tests stay skipped
unless their documented explicit gates are satisfied.
Pending, failed or unavailable required checks prevent a feature-complete
claim. Report local offline status, all six CI outcomes and live-evidence
qualification separately. Publication/CI execution still requires its
applicable approval; missing permission is a blocker, not a passed check.

## 2. Run without tracing

The application reads environment variables, not `.env` files automatically.
In the app's shell, unset/empty `LANGFUSE_HOST` and do not set trace credentials:

```powershell
$env:LANGFUSE_HOST = ""
.\run.ps1
```

Starting the app is an explicit operator action. Open its printed loopback URL.
Tracing must be shown as unavailable/not configured, with no Langfuse dispatch.
Uploads and answering remain usable when their independent local prerequisites
are ready. Model calls still require approval and manually prepared models.

Completed tracing-only private context is cleared after finalization/export
disposition. Content-free trace views expire after 30 idle minutes or earlier
result/session disposal; only explicit interaction resets this clock, not
background polling. Expired trace views do not remove an answer, revoke shared
destination approval or resubmit/export an old request.

## 3. Prepare local Langfuse separately

Obtain explicit service/download authorization first. Use a separate operator
directory, not the application repository. Do not overwrite an existing
deployment or its environment/volumes.

Prerequisites: Git, Docker with Compose plugin, sufficient disk/RAM, and a
POSIX shell with `openssl`. On Windows use Docker Desktop and WSL or Git Bash
for the official setup script; the app itself remains Windows/Python.
Official VM guidance is 4 cores, 16 GiB RAM and 100 GiB disk, not a measured local
minimum. Current Compose includes web, worker, gateway, ClickHouse, MinIO, Redis
and Postgres.

Follow the [official Compose instructions](https://langfuse.com/self-hosting/deployment/docker-compose):

```text
git clone https://github.com/langfuse/langfuse.git
cd langfuse
git checkout <operator-selected-exact-compatible-release-tag>
```

The release-tag parameter must be resolved before startup, not pasted literally.
Use a supported v4 release >=4.59.0 for the pinned Python SDK 5.2.0.
Inspect that revision's Compose file and set its supported exact image tags;
record release commit and resolved image identities for reproduction. Do not
assume `main`, `4`, or an untagged image is reproducible. If the chosen release
uses different services/variables, follow its matching official instructions.

Before first startup, use that version's documented secret-generation procedure
in an operator-owned `.env`, replacing every `CHANGEME` default. Configure:

- Postgres password and its matching `DATABASE_URL`;
- `SALT`, `NEXTAUTH_SECRET`, and 64-hex `ENCRYPTION_KEY`;
- ClickHouse password and Redis authentication;
- MinIO root password and matching event/media/batch S3 secret access keys.

Keep secret values out of this repository, command transcripts and screenshots.
The `.env` is consumed by Compose, not by the Python app. Existing volumes may
retain earlier passwords; diagnose deliberately rather than deleting them.

Bind **every host-published port** to `127.0.0.1`. Stock current Compose exposes
web 3000, MinIO 9090 and optional gateway 3031 without a loopback prefix; adjust
them before startup and inspect all other mappings. Typical safe mappings are
`127.0.0.1:3000:3000`, `127.0.0.1:9090:9000` and the gateway's actual
host/container ports with the same loopback prefix. Verify the effective
configuration locally; `docker compose config` can reveal resolved secrets,
so never save/share its raw output.

Disable optional server telemetry (`TELEMETRY_ENABLED=false` where supported),
do not configure an external gateway/model route, and confirm no proxy/tunnel/
forwarding in the entire delivery path. Docker-published ports can bypass host
firewall assumptions. Verify local media behavior if that release requires it;
this application exports no media.

After those checks and approval:

```text
docker compose up -d
docker compose ps
curl -sf http://127.0.0.1:3000/api/public/health
```

These are manual setup/readiness checks outside the app, not an app delivery
check. Expect an OK/version health response and healthy required services;
record the actual compatible server version. If not ready, troubleshoot before
granting the application permission.

Open the local web service, create a local account/organization/project and
project API keys using the actual UI. There is no default login. Never retain
account information or keys in evidence.

Nondestructive shutdown is `docker compose down`. Do not add volume-removal
options; they delete persisted traces and require separate deliberate approval.

## 4. Configure and authorize the application

Set environment variables in the process that starts the app:

```powershell
$env:LANGFUSE_HOST = "http://127.0.0.1:3000"
# Set LANGFUSE_PUBLIC_KEY and LANGFUSE_SECRET_KEY privately in this shell.
# Do not paste their values into documentation or chat.
.\run.ps1
```

Use the app's existing `LANGFUSE_HOST` setting; the SDK documentation's
`LANGFUSE_BASE_URL` alone is not app configuration. Missing keys mean unavailable,
not an invitation to use a default cloud destination.

Read the updated disclosure. Confirm the complete local delivery path and
affirm renewed question metadata approval for this process. Legacy approval
does not authorize expanded question export. External destinations instead
require a destination-bound external grant and renewed scope.
Case selection/metadata approval does not authorize content export.

Prepare Ollama and the existing embedding cache separately with approval,
without automatic downloads. The app owns its Ollama listener; an unrelated
Desktop/service listener on the configured port is not reusable. Resolve the
conflict deliberately before submitting, or use a separately configured unused
literal-loopback port. Keep existing runtime limits and ownership.

## 5. Execute and inspect one authorized case

Apply all [evidence approval gates](contracts/successful-run-evidence.md).
Record `git rev-parse HEAD` and `git status --short` without retaining secret
diffs. Use the original bundled evaluation sources, not an arbitrary same-name
replacement. Index through the existing upload workflow with the ready local
embedding model.

In Ask Questions, select `orchard-hives` and separately confirm the disclosed
question and expanded eligible retrieved/cited identifier fields for this
submission. Submit the actual bundled question:
"How many beehives does Cedar Grove Orchard maintain?"

Require an actual supported answer citing the verified sample source. The
bundled expected point is 18 beehives, but a fixture/expected point is not a live
answer. Abstention, malformed output or missing citation does not qualify.

Record request correlation and execution time. Application export remains
unconfirmed. As the independently authorized evaluator, inspect the local
Langfuse UI, locate the actual trace by its trace ID/request metadata and time,
and inspect its executed tree, timing, model/usage and source roles.
Use the actual interface's search/filter controls; do not assume a particular
version's labels. Keep inspection manual and bounded. Temporary absence or an
unmatched request/destination alone means unverified, not confirmed; it does
not override a definitive answer/instrumentation failure already observed.

Record applicable approval attestations, persistence status and qualifying
coverage separately. Compare the inspected trace with the executed owner
observations: every required step and actual call, including retries/conversions,
must be present with correct nesting/timing and retrieved/cited roles.
Known missing/invalid required detail means failed qualification even if the
trace persisted. Truthfully unavailable provider usage is allowed; a skipped
call must not be invented. Follow the evidence contract's classification order.

Retain a sanitized screenshot or exported summary plus every required field in
the [evidence contract](contracts/successful-run-evidence.md). Exclude secrets,
account details, unrelated traces and unapproved content. Do not make the trace
public, generate a report, or package a submission.

## 6. Troubleshooting and expected states

| Symptom | Safe response |
|---|---|
| Tracing not configured / keys missing | Keep answering; set private environment config only if export desired |
| Legacy approval / renewal required | Read updated fields and affirm; no expanded question dispatch before that |
| Interrupted approval/schema update | Keep last validated grants, withhold uncommitted scope; if validation is unavailable disable affected export and show safe recovery guidance |
| Local confirmation lost after restart | Reconfirm the current process/path; do not persist local consent |
| Revoked or destination changed | New dispatch disabled; delivered data not recalled; no automatic replay |
| Model not ready / owned port occupied | Follow existing local runtime guidance; no fallback/download |
| Evaluation identifiers omitted | Exact case/consent/provenance failed; opaque trace and safe diagnostic, answer unchanged |
| Worker terminated | Minimal same-root failure, received steps retained, lost end/usage explicitly unavailable |
| Tracing view expired after inactivity | Keep the answer; no replay/revival; a new explicitly submitted request gets its own identity |
| HTTP/auth/partial-ingestion failure | Separate safe trace warning; inspect configuration privately, preserve answer |
| Accepted export but no visible matching trace | App stays unconfirmed; evaluator checks authorized destination/version/time, records limitation |

Successful-run evidence is confirmed only when all applicable approvals,
actual cited success, matching inspected persistence, complete qualifying
coverage and safe retained evidence exist. Otherwise definitive observed
failure means failed; missing/inconclusive prerequisites or evidence means
unverified. Offline checks alone do not complete the live-evidence gate.
