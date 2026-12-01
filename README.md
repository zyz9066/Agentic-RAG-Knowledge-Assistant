# Agentic RAG Knowledge Assistant

A local Python application for uploading knowledge files, indexing them with
FastEmbed, and retrieving ranked evidence with source provenance. Feature 001
does not generate answers; retrieval candidates are not a guarantee of
relevance or sufficient evidence.

## Setup and launch

Requirements: Python 3.11-3.13 and `uv`.

```powershell
uv sync --locked
.\run.ps1
```

`run.ps1` starts Streamlit on `127.0.0.1`. The application refuses an unset or
non-loopback effective bind address. Keep Streamlit's security protections
enabled. Loopback binding is not authentication against other local processes;
keep the knowledge directory on an unshared local location.

The launcher uses Streamlit's `st.App` wrapper to stop queued WebSocket sends
after a disconnect. On Windows it uses the selector event loop for server
sockets, avoiding Proactor socket-shutdown callbacks. Question workers and
Ollama still use synchronous process/pipe APIs; no asyncio subprocess support
is required by the app. Restart through `run.ps1` to apply launcher changes.
Open the URL printed in the terminal (normally `http://127.0.0.1:8501`);
the ASGI launcher does not automatically open a browser.
The console prints startup progress, then `Uvicorn running on <URL>` only after
the listener binds successfully. Press Ctrl+C to stop; shutdown and process
exit messages confirm when the server is no longer running.

Settings are read from environment variables; the application does not
automatically load a `.env` file for direct Python invocation. `run.ps1` loads
the repository `.env` file before starting the app, while existing process
environment variables take precedence. See [.env.example](.env.example) for supported
names. The default database is `data/knowledge/knowledge.sqlite3`, and the local
embedding model cache is separate at `data/model-cache`.

The first indexing or retrieval operation may download the configured
`BAAI/bge-small-en-v1.5` model files. This download does not send document text.
To operate offline, prepare the model cache beforehand. A missing model or
failed download is reported; the application does not silently switch models.
Documents are limited to UTF-8 text and text-extractable, unencrypted PDFs.
Retrieval targets English; quality for other languages is not guaranteed.

## Upload and retrieval

Submit files from the Streamlit form. Each submitted file receives an
independent textual status; application checks enforce a maximum of 10 files
and 10 MiB per file, regardless of client-side widget behavior. Documents and
vectors are stored together in SQLite and become visible only after a complete
transactional commit. Replacing a failed document preserves its previous
committed version.

To inspect ranked evidence and provenance from a terminal:

```powershell
uv run --locked python -m app.retrieval_check --help
uv run --locked python -m app.retrieval_check "Where is the observatory?"
```

The command prints JSON evidence records containing text, filename, chunk ID,
and cosine score. Scores are not calibrated relevance probabilities. The
default offline test suite uses deterministic substitutes and does not
download a model or contact Langfuse.

## Ask questions locally

Feature 002 uses a manually installed Ollama runtime and a manually prepared
local answer model. Install Ollama from its official distribution, then
prepare the default model while the Ollama service is available:

```powershell
ollama pull qwen2.5:7b
ollama list
```

The application never downloads or falls back to a model. On the first
submitted question with indexed documents, it starts its own `ollama serve`
process on the configured loopback address and reuses it across questions and
browser sessions. It refuses an already occupied port, disables Ollama cloud
features and environment proxies for that process, and stops it when Streamlit
exits. The model pull is a separate operator action and requires network access.
The default model is several
gigabytes; runtime memory and response latency depend on the machine and
context. The answer model is not used to index documents.

Configure `ANSWER_MODEL`, `OLLAMA_HOST`, and `OLLAMA_EXECUTABLE` through
environment variables; see [.env.example](.env.example). `OLLAMA_HOST` must
use literal `http://127.0.0.1` with an optional port. `OLLAMA_EXECUTABLE` may
be an executable path if Ollama is not on `PATH`. `run.ps1` loads repository
`.env` values, with existing process environment variables taking precedence.
Direct invocation with `python -m app.server` requires you to set variables
first. Use non-sensitive material for manual model checks.

Ollama HTTP failures report a status code in the terminal without logging
prompts, response bodies, or credentials. Rejected requests (400/422) and server
failures (5xx) have separate UI guidance; server failures require checking
Ollama's logs and available memory. The approximate-token-count warning from
CrewAI is informational, not an HTTP or answer failure; no native tokenizer
is available for this adapter.

The Ask Questions view returns claim-level citations and may abstain when
retrieved evidence is insufficient. A valid empty draft is a normal abstention,
not a workflow failure; it requires no verifier model call. Malformed model
output still produces a workflow failure rather than being treated as abstention.
Uncited draft claims are excluded as unsupported, and repeated candidate
references are deduplicated. An answer still requires verified retrieved
citations; fabricated references or support decisions without citations fail
validation.
On submission, "Preparing your question..." appears before local runtime
startup and worker launch, followed by "Processing your question..." while
the worker is running. Startup feedback clears on completion or failure.
Submitting an empty or whitespace-only question clears the previous completed
result and its request-specific messages before prompting for a question.
It does not cancel a question that is still processing.
A changed source invalidates affected
claims on the next app rerun or interaction; an idle page cannot detect a
change until that happens. Ordinary question traces exclude question and
document content. Export remains separately disabled or authorized under the
trace controls described above. Evaluation-trace question/source fields need
separate per-run confirmation and exact source-eligibility checks. Langfuse
flush alone is reported as unconfirmed, not as confirmed delivery.

Run the local evaluation only after manually preparing the embedding cache,
indexing the bundled evaluation sources, and confirming use of the local
answer model:

```powershell
uv run --locked python -m scripts.evaluate_feature_002 --dataset evaluation\feature_002\cases.jsonl --confirm-local-model
```

The evaluator writes one JSONL observation per case to standard output.
Review fields remain pending; it does not calculate quality metrics or create
the final evaluation report.

## RAG evaluation report

After implementation and testing, explicitly request `/rag-evaluation-report`
in the supported Copilot host. The skill is configured for explicit invocation
and instructs the agent not to run it during upload, questions, or
implementation; host enforcement remains unverified. It checks readiness, asks
for confirmation if evidence cannot verify it, and requests approval before
replacing an existing
`reports/rag-evaluation-report.md`. It marks unsupported metrics unavailable
and explains missing evidence rather than inventing results.

Shareable project artifacts may be inspected by default; local run results and
trace summaries require permission unless supplied for the report. Langfuse
access and live-model runs require separate authorization. Permission to
inspect content is not permission to disclose it. The offline checks in
[the report quickstart](specs/003-rag-evaluation-report/quickstart.md) exercise
the helper, not actual agent or host behavior; host discovery and explicit
agent execution must be verified separately.

## Trace privacy and permissions

Tracing is optional. Configure `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, and
`LANGFUSE_SECRET_KEY` only when needed; never commit real credentials. With no
host configured, the application reports tracing as unavailable and indexing
continues.

The UI displays the destination and exported field categories before enabling
trace export. External export remains disabled until explicitly authorized and
can be revoked. A loopback Langfuse destination instead requires an explicit,
process-lifetime confirmation and an application-verified direct loopback
connection. Confirmation is required again after application restart and can
be invalidated when routing changes. Local confirmation does not establish that
the service is forwarded or that an external destination is authorized.
Renewed question-metadata approval is separate from legacy destination
permission: legacy grants remain limited and cannot enable the expanded
question trace fields until the current v2 disclosure is affirmed. Evaluation
question and source identifiers require a separate per-submission confirmation.
The application never performs destination inspection or reports successful
delivery without authorized evaluator-side evidence.
the receiving service will not forward data; the user is responsible for that
service's configuration. Trace payloads exclude document text, questions,
filenames, paths, vectors, credentials, and raw exceptions.

Indexing uses the local embedding model and has no external indexing provider
configured. Indexing authorization is distinct from trace-export permission.
The application cannot recall data already delivered to a trace destination.

## Checks

```powershell
uv run --locked ruff check app tests
uv run --locked ruff format --check app tests
uv run --locked pyright
uv run --locked pytest
```

The real-model check is opt-in and requires a preloaded model cache:

```powershell
$env:RUN_QUESTION_MODEL_TESTS = "1"
uv run --locked pytest tests\integration\test_real_question_model.py
```

The live Langfuse smoke check is also opt-in, sends only a synthetic allowlisted
trace, and requires credentials and an explicitly authorized destination:

```powershell
$env:RUN_LANGFUSE_QUESTION_TESTS = "1"
uv run --locked pytest tests\integration\test_live_question_trace.py
```

Use temporary, non-sensitive data for manual verification. AppTest cannot
establish browser transport-limit behavior, keyboard operation in the rendered
browser, or screen-reader behavior; follow the manual checks in
[the feature quickstart](specs/001-knowledge-upload-indexing/quickstart.md).

## Removing local knowledge

Stop the Streamlit application first. The default knowledge database and its
SQLite journal files and reservation metadata are project-owned persistent
knowledge data. The following commands remove only those named paths; if
`KNOWLEDGE_DIR` is customized, use that configured directory instead.

PowerShell:

```powershell
$database = ".\data\knowledge\knowledge.sqlite3"
Remove-Item -LiteralPath $database, "${database}-journal", "${database}-wal", "${database}-shm" -Force -ErrorAction SilentlyContinue
$reservations = "${database}.reservations"
if (Test-Path -LiteralPath $reservations) {
    Remove-Item -LiteralPath $reservations -Recurse -Force
}
```

Linux:

```sh
rm -f -- data/knowledge/knowledge.sqlite3 \
  data/knowledge/knowledge.sqlite3-journal \
  data/knowledge/knowledge.sqlite3-wal \
  data/knowledge/knowledge.sqlite3-shm
rm -rf -- data/knowledge/knowledge.sqlite3.reservations
```

These commands do not remove backups, copies made by other software, or data
already sent to an external provider, and they do not guarantee secure erasure.
The separate model cache contains model files, not uploaded documents.
