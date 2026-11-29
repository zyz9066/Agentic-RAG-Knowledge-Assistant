# Quickstart: RAG Evaluation Report

This is a validation guide for after implementation. Planning and
implementation do not invoke the skill or generate the actual report.

Current verification: offline helper and application checks have been run;
fresh-chat slash-command discovery, agent execution, and automatic-invocation
behavior remain unverified in the intended VS Code Copilot host. VS Code was
observed, but the fresh-chat discovery check was not performed to avoid
disturbing an apparent unsent draft.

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
uv run --locked pytest tests\unit\test_rag_evaluation_report.py tests\unit\test_question_workflow.py tests\unit\test_retrieval.py
uv run --locked ruff check scripts\rag_evaluation_report.py tests\unit\test_rag_evaluation_report.py
uv run --locked ruff format --check scripts\rag_evaluation_report.py tests\unit\test_rag_evaluation_report.py
uv run --locked pyright
```

The test file executes the required helper using synthetic fixtures:
readiness confirmation and denial, status-dependent metric fields and inventory,
optional-evidence read failures, no-clobber creation, a newly appeared target,
declined or stale overwrite approval, and staging/replacement failures. Exercise
the real helper interface used by the skill, including rendered report output.
Also check metadata and required helper wiring. All test writes must remain in
temporary directories; the repository report target must remain untouched.
These checks do **not** prove that an agent or host follows the instructions,
that evidence is truthful, or that disclosure was authorized.

### Retrieval evidence cases

Exercise the helper and rendered report with sufficiently supported examples
and insufficient inputs for each FR-007a retrieval metric:

- Precision@k and Hit Rate@k: ranked results and judgments sufficient for
  the evaluated top-k; missing ranks or insufficient judgments are not
  measured. A known relevant top-k result can establish a hit without treating
  other unjudged results as irrelevant.
- Recall@k and chunk coverage: a relevant set or expected items sufficient
  for the denominator; missing denominators are not measured.
- MRR: judgments through the first relevant result, or through the evaluated
  ranking if none is found; incomplete earlier judgments are not measured.
- nDCG: ranked relevance grades and an independently defined ideal ranking;
  missing grades or the ideal ranking are not measured.
- Context relevance: judgments for the evaluated context; missing judgments
  are not measured.

Check source/chunk granularity, cutoff where applicable, eligible-case and
labeled-pool scope, and explicit counts for excluded undefined denominators.
Check that supplied judgments beyond the cutoff do not contradict the relevant
total or ideal ranking. An excluded zero-denominator case need not have a
ranking, but supplied positive judgments must be treated as a conflict.
Never convert unjudged items to irrelevant. If the remaining eligible evidence
is insufficient for a metric, it must appear as `Unavailable` with
missing-evidence guidance, not as a measured result.

### Record the final test state

After documentation, discovery remediation, and task-status updates are
complete, rerun the checks above, including the application workflow and
retrieval tests rather than only the report-helper tests. Record each command,
scope and actual outcome, plus the revision and a working-tree identity both
before and after the run. The identity must cover staged and unstaged changes and evaluated
untracked files; if permitted evidence cannot establish it, do not claim a
match. Store the record in a protected location outside the evaluated worktree
without secrets or unnecessary content. Do not equate a failed run with a
pass. If the state changes during or after the run, including a task-marker
edit, rerun on the final state and refresh the record or mark the match
unverified. Later inspection of local run results still requires permission
unless the evaluator supplies them for the report.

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
