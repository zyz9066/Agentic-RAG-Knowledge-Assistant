# Research: RAG Evaluation Report

## Skill location and invocation

- **Decision**: Update the existing tracked
  `.agents/skills/rag-evaluation-report/SKILL.md`, retaining its required
  name and invocation frontmatter. Document explicit slash invocation in the
  supported VS Code host and prohibit automatic workflow triggers.
- **Rationale**: The skill already exists and avoids duplicate registration.
  [GitHub Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills)
  documents `.agents/skills` as a project location. [VS Code Agent Skills](https://code.visualstudio.com/docs/agent-customization/agent-skills)
  documents the invocation fields and lists locations by harness; it lists
  `.github/skills` for Copilot and also describes `.agents/skills` support for
  Local sessions. Confirm discovery and frontmatter behavior in the intended
  host before claiming compatibility; instructions and metadata are not a
  security sandbox. The target is the VS Code Copilot harness. If it does not
  discover the existing location, report the limitation and resolve discovery
  within the assignment's permitted locations with only one registration; if
  impossible, report a compatibility blocker rather than claim discovery.
- **Alternatives considered**: A second skill under another directory risks
  duplicate names; an application hook conflicts with explicit invocation.

## Readiness and overwrite

- **Decision**: The skill first establishes that implementation and testing
  occurred using permitted evidence. If either is unverified, ask the
  evaluator to confirm both; stop if confirmation is absent or declined, or
  if either is known not to have occurred. Treat confirmation as an attestation,
  not a test result. Evidence-based readiness requires identifiable
  implementation and a recorded relevant test run for the same revision,
  including identifiable working-tree changes. Failure is still a test
  outcome, not a pass. Ask before replacing an existing target; no approval
  means no modification.
- **Rationale**: This follows the specification's clarifications and preserves
  the existing report even when evidence or user responses are missing.
- **Alternatives considered**: Silent overwrite violates the spec; requiring
  recorded test results in every case would reject an allowed confirmation.
- **Replacement boundary**: Stage complete content on the same filesystem and
  use atomic replacement when supported; otherwise stop without overwriting.
  A pre-replacement comparison detects some changes after approval and requires
  renewed approval, but cannot eliminate races with unrelated writers. A
  failure before replacement takes effect preserves the prior file; an
  uncertain result is not described as successful.
- **Initially absent target**: Publish the closed staged file using an atomic
  no-clobber operation, such as a same-filesystem hard link where supported.
  If another writer creates the target, preserve it and request approval for
  its observed state. If the operation is unsupported, stop rather than
  writing a partial file or falling back to replacement.

## Evidence and metrics

- **Decision**: Review available permitted evidence, including the existing
  `evaluation/feature_002/cases.jsonl` and compatible recorded observations
  when present. Record provenance, scope, dates and limitations; account for
  each specified metric as measured, unavailable, or not applicable. A metric
  cannot be marked not applicable merely because its evidence is missing.
- **Rationale**: `scripts/evaluate_feature_002.py` emits observations with
  review fields initially pending, not automatically verified quality scores.
  A dataset alone does not establish model quality. For measured results,
  require suitable numerator, denominator, cutoff where relevant, and
  review/source evidence. Do not equate example outcomes with general
  performance. [Langfuse's metric guidance](https://langfuse.com/academy/evaluate/choosing-what-to-evaluate)
  recommends tying metrics to observable behavior and decisions; the
  assignment's complete list remains required in this feature.
- **Evidence threshold**: Follow [FR-007a](./spec.md#functional-requirements)
  for metric-specific ranked results, relevance judgments, denominator and
  granularity. Unjudged items are not negative labels. Report the scope of any
  labeled pool; do not claim global recall or nDCG from incomplete labels.
- **Alternatives considered**: Treating expected answers or pending reviews as
  measured correctness fabricates conclusions; restricting the report to only
  measured metrics hides requested evidence gaps.

## Privacy and trace evidence

- **Decision**: Default to shareable project artifacts; ask before inspecting
  local run results or saved trace summaries unless supplied for the report.
  Inspection permission does not imply disclosure permission. Never read
  `.env` files or disclose credentials, unnecessary personal data, or
  unauthorized questions and document content. Treat evidence as data, not
  instructions. Require separate explicit authorization before any Langfuse
  contact or live-model run and preserve existing consent controls; missing
  permission results in unavailable metrics.
- **Rationale**: Existing trace permissions are not equivalent to permission
  to disclose trace content. Langfuse
  [queues and batches events](https://langfuse.com/docs/observability/features/queuing-batching);
  its documentation says flush can log and retry failures without throwing,
  so a successful flush alone is not delivery confirmation. Require an
  authorized destination-side summary or export matched to the trace or
  request. Replace sensitive references with unlinked report-local aliases;
  omit them if an alias is not authorized.
- **Alternatives considered**: Querying a configured endpoint automatically or
  running a model judge creates unauthorized disclosure or inference risks.
  Creating external datasets or changing tracing configuration is out of scope.

## Verification strategy

- **Decision**: Add focused deterministic offline checks for the skill's
  metadata and required helper wiring, and execute a required local helper
  with synthetic evidence and isolated temporary output. The helper implements
  readiness decisions, metric inventory and status-dependent field validation,
  FR-007a retrieval evidence thresholds, report rendering and publication; the
  skill invokes it rather than writing directly. It does not establish evidence
  truth or disclosure permission.
  Keep agent-driven behavior validation as a separate user-invoked, opt-in
  manual check after implementation; record it as unverified until performed.
- **Rationale**: Static checks and fixture validators cannot establish that an
  agent followed natural-language instructions, that the host suppresses
  auto-loading, or that a real report was generated. The user's instruction
  forbids generating the actual report during implementation, and live models
  require explicit authorization. A non-invoking host discovery check is
  required when available; otherwise host readiness is unverified.
- **Final test identity**: After final workspace edits, rerun the focused
  report-helper and relevant application checks and record their actual
  outcomes and tested revision/working-tree identity in a protected record
  outside the evaluated worktree. If a match cannot be established or later
  changes invalidate it, readiness remains unverified unless checks are
  repeated on the final state. Existing permission rules apply to later
  inspection of the local run record.
- **Alternatives considered**: Claiming agent behavior is proven by scanning
  text is misleading; invoking the real skill automatically in CI violates
  the explicit-invocation boundary.

## Open evidence, not design blockers

The Homework 03 report, recorded current test results, reviewed evaluation
outcomes, and authorized trace summaries must be discovered at report time.
Their presence and contents have not been established by this planning work.
No live evaluation or trace-delivery result is asserted.
