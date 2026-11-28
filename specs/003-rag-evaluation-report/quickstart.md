# Quickstart: RAG Evaluation Report

This is a validation guide for after implementation. Planning and
implementation do not invoke the skill or generate the actual report.

## Prerequisites

- Use the repository's supported Python and `uv` environment. Existing
  dependencies are described in [the README](../../README.md).
- Use the VS Code Copilot harness. After the skill is updated, start a fresh
  chat and check its slash-command discovery without invoking it. If the
  existing project skill location is not discovered, report that limitation
  and resolve discovery within the assignment's permitted locations without
  registering a duplicate; otherwise report a compatibility blocker. Record
  the host and result. If the check cannot be performed, record host readiness
  as unverified and do not claim the feature is host-ready.
- Use synthetic, non-sensitive fixtures and temporary paths for offline tests.
  No Ollama, Langfuse connection, credentials, or model download is needed.

## Automated offline checks

After implementation, run from the repository root:

```powershell
uv run --locked pytest tests\unit\test_rag_evaluation_report.py
uv run --locked ruff check scripts\rag_evaluation_report.py tests\unit\test_rag_evaluation_report.py
uv run --locked ruff format --check scripts\rag_evaluation_report.py tests\unit\test_rag_evaluation_report.py
uv run --locked pyright
```

The planned test file executes the required helper using synthetic fixtures:
readiness confirmation and denial, status-dependent metric fields and inventory,
optional-evidence read failures, no-clobber creation, a newly appeared target,
declined or stale overwrite approval, and staging/replacement failures. Exercise
the real helper interface used by the skill, including rendered report output.
Also check metadata and required helper wiring. All test writes must remain in
temporary directories; the repository report target must remain untouched.
These checks do **not** prove that an agent or host follows the instructions,
that evidence is truthful, or that disclosure was authorized.

## Explicit host verification

Only after implementation and testing, and with a user's explicit request and
any necessary model-use authorization, conduct a separate host check using an
isolated test workspace and synthetic evidence. Invoke
`/rag-evaluation-report` yourself. Verify the readiness prompt when evidence
is inconclusive, refusal when prerequisites are known unmet, every metric's
status and supporting details, privacy and trace boundaries, and an overwrite
prompt that leaves a declined existing report unchanged. Test a write failure
before replacement takes effect in the isolated workspace and confirm the
previous report is preserved and the failure reported. For a report changed
after approval, confirm that a detected change stops replacement and prompts
for fresh approval; record the remaining race with unrelated writers.
Also create a target after the initial absence check and confirm it is not
overwritten without fresh approval. Confirm that an optional evidence read
failure is surfaced and disclosed in a safe, qualified report.
Exercise revision-matched versus unverified readiness, permission for local
run results and trace summaries, safe source aliases, sufficiently judged
retrieval metrics, and destination-side delivery evidence. The synthetic
report must not be mistaken for the actual project report.

Separately observe that ordinary upload, question answering, and implementation
do not automatically invoke the skill in the intended host. A metadata check
alone is not proof of host behavior. Record the host, scenario, result and
any checks not run. Do not contact Langfuse or run a live model without
separate explicit authorization.

## Actual report

After implementation and testing are complete, request the actual report
explicitly in the real project workspace only when desired. The skill writes
the target described in [the contract](./contracts/report-skill.md), asking
before replacement and explaining unavailable evidence. The report is not an
output of `/speckit-plan`, `/speckit-implement`, or the offline checks above.
