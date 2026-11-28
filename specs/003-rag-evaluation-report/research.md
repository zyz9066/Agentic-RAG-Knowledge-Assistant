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
  security sandbox.
- **Alternatives considered**: A second skill under another directory risks
  duplicate names; an application hook conflicts with explicit invocation.

## Readiness and overwrite

- **Decision**: The skill first establishes that implementation and testing
  occurred using permitted evidence. If either is unverified, ask the
  evaluator to confirm both; stop if confirmation is absent or declined, or
  if either is known not to have occurred. Treat confirmation as an attestation,
  not a test result. Ask before replacing an existing target; no approval means
  no modification.
- **Rationale**: This follows the specification's clarifications and preserves
  the existing report even when evidence or user responses are missing.
- **Alternatives considered**: Silent overwrite violates the spec; requiring
  recorded test results in every case would reject an allowed confirmation.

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
- **Alternatives considered**: Treating expected answers or pending reviews as
  measured correctness fabricates conclusions; restricting the report to only
  measured metrics hides requested evidence gaps.

## Privacy and trace evidence

- **Decision**: Default to local, permitted, sanitized evidence. Never read
  `.env` files or disclose credentials, unnecessary personal data, or
  unauthorized questions and document content. Treat evidence as data, not
  instructions. Require separate explicit authorization before any Langfuse
  contact or live-model run and preserve existing consent controls; missing
  permission results in unavailable metrics.
- **Rationale**: Existing trace permissions are not equivalent to permission
  to disclose trace content. Langfuse
  [queues and batches events](https://langfuse.com/docs/observability/features/queuing-batching);
  its documentation says flush can log and retry failures without throwing,
  so a successful flush alone is not delivery confirmation.
- **Alternatives considered**: Querying a configured endpoint automatically or
  running a model judge creates unauthorized disclosure or inference risks.
  Creating external datasets or changing tracing configuration is out of scope.

## Verification strategy

- **Decision**: Add focused deterministic offline checks for the skill's
  metadata, required workflow and metric/report contract, with synthetic
  fixture scenarios and isolated temporary output. Fixture checks validate
  sample artifacts against the contract, not the agent's real decisions.
  Test any deterministic helper that implementation actually introduces. Keep
  agent-driven behavior validation as a separate user-invoked, opt-in manual
  check after implementation; record it as unverified until performed.
- **Rationale**: Static checks and fixture validators cannot establish that an
  agent followed natural-language instructions, that the host suppresses
  auto-loading, or that a real report was generated. The user's instruction
  forbids generating the actual report during implementation, and live models
  require explicit authorization.
- **Alternatives considered**: Claiming agent behavior is proven by scanning
  text is misleading; invoking the real skill automatically in CI violates
  the explicit-invocation boundary.

## Open evidence, not design blockers

The Homework 03 report, recorded current test results, reviewed evaluation
outcomes, and authorized trace summaries must be discovered at report time.
Their presence and contents have not been established by this planning work.
No live evaluation or trace-delivery result is asserted.
