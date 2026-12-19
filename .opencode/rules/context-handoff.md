# Context and review handoffs

## Task receipt

Build and Engineer keep the current session and report:

- Outcome and changed files.
- Decisions and evidence: code paths, SQL/artifact hashes, approved target, observed timestamp and Guide UUID/version where relevant.
- Checks actually executed and exact status: passed / findings / blocked / not run, with paths to details.
- Durable context: draft paths and claims changed, or `no durable context change`; deployment state and Git/CI status.
- Required user actions, unresolved questions and whether independent review ran.

## Engineer review brief

For complex or tracked work, give each reviewer the same concise brief: goal, approved scope, relevant paths, source revision and working-tree digest, source/target environment, acceptance criteria, constraints, Guide UUID/version or local draft path, evidence pointers and blockers. Include only necessary excerpts. Never send raw full catalogs, all Guides, entire manifests, transcripts, tokens or row-level query results.

Launch `review-glm` and `review-deepseek` independently and do not share their findings with each other. Add `security-reviewer-mistral-large-4` for the security triggers in `opencode-review`.

Persist technical outputs in ignored `.analysis/altimate/` or the approved dbt evidence directory. Keep reusable, non-sensitive summaries in PR notes or ignored task evidence; do not commit row-level dumps. Git-ignored `analysis/` files are personal scratch, not shared organization memory or CI input.

Bind every receipt to the exact Git revision and working-tree source digest. After fixes, identify which checks applied to earlier source. Development runtime, source review, production deployment and Guide publication are separate states. After compaction, reopen evidence and relevant Guides rather than relying on unsupported recollection.
