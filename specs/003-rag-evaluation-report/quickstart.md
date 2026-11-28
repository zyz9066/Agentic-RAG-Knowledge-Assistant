# Quickstart: RAG Evaluation Report

This is a validation guide for after implementation. Planning and
implementation do not invoke the skill or generate the actual report.

## Prerequisites

- Use the repository's supported Python and `uv` environment. Existing
  dependencies are described in [the README](../../README.md).
- Use a supported VS Code Copilot skill host. After the skill is updated,
  start a fresh chat and check its slash-command discovery without invoking it.
- Use synthetic, non-sensitive fixtures and temporary paths for offline tests.
  No Ollama, Langfuse connection, credentials, or model download is needed.

## Automated offline checks

After implementation, run from the repository root:

```powershell
uv run --locked pytest tests\unit\test_rag_evaluation_report.py
uv run --locked ruff check tests
uv run --locked ruff format --check tests
uv run --locked pyright
```

The planned test file checks metadata and instruction/report contract
coverage. Use synthetic fixtures for measured, unavailable and not-applicable
entries, missing/conflicting evidence, pending reviews, privacy boundaries,
readiness and overwrite decisions, flush-only evidence, and write failures.
Contract checks inspect specified instructions or synthetic example artifacts;
they do not execute the skill. Exercise actual deterministic helpers if added.
All test writes must remain in temporary directories; the repository report
target must remain untouched. These checks do **not** prove that an agent or
host follows the instructions.

## Explicit host verification

Only after implementation and testing, and with a user's explicit request and
any necessary model-use authorization, conduct a separate host check using an
isolated test workspace and synthetic evidence. Invoke
`/rag-evaluation-report` yourself. Verify the readiness prompt when evidence
is inconclusive, refusal when prerequisites are known unmet, every metric's
status and supporting details, privacy and trace boundaries, and an overwrite
prompt that leaves a declined existing report unchanged. Test a write failure
in the isolated workspace and confirm it is reported. The synthetic report
must not be mistaken for the actual project report.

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
