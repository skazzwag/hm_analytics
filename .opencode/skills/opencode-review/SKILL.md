---
name: opencode-review
description: 'OpenCode workflow: Coordinate or perform independent GLM, DeepSeek and security reviews of exact-revision source and evidence. Use after complex implementation or for targeted confirmation; reviewers never edit source.'
---

# Independent review protocol

> **Primary tool:** OpenCode agents and skills. This workflow has no standalone execution engine and grants no runtime permission.

## Engineer coordinator

1. Record the Git revision, working-tree digest, approved scope, affected paths, acceptance criteria, target environment, Guide UUID/version where relevant, evidence pointers and known blockers. Include only necessary excerpts, not full catalogs, transcripts or row dumps.
2. Launch `review-glm` and `review-deepseek` in parallel with identical briefs. Do not share either reviewer's findings with the other.
3. Add `security-reviewer-mistral-large-4` for credentials or secret loading, personal data, access or sharing, reverse ETL exports, MotherDuck identities, the dev runner, Docker/CI/deployment, dependencies, hooks or dbt packages.
4. Synthesize both correctness reports and any security report without hiding disagreements. Reviewers do not edit source. Any fix requires the normal approved implementation scope.
5. Report whether the **final** revision was reviewed. Source changes invalidate earlier evidence; a targeted recheck requires explicit approval.

## Independent reviewer

Access precondition: confirm that read/glob tools can access the repo `.opencode/opencode.json`, the global `opencode.json` when present, and at least one agent definition. If those reads fail, return an explicit **access-blocked** report immediately; never substitute an acknowledgement or empty result for a review. Backup comparison is optional: if backup access is blocked, record that limitation and continue inspecting current source. Do not claim any criterion passed without current-source evidence.

Load the rules and skills relevant to the change. Inspect source status/diff and identify the exact revision/digest. Challenge assumptions, tests, runtime scope, security and Guide accuracy. Inspect project code before executing it; source-read-only does not mean tests or builds are side-effect free.

Review focus:
- Ingestion: source contracts, grain, keys, null/reject behavior, pagination, incremental boundaries, replay idempotency and isolated state.
- Transformation: dbt layers, docs/tests, join cardinality, temporal boundaries, exclusions, composite keys and reconciliation.
- Configuration: merged permission order, external paths, credential exposure, shell/Code Mode routes, dependencies and deployment boundaries.
- Analysis: marimo/Altair reproducibility, bounded data, grain/units/timezone and export privacy.
- Guides: actual local implementation, UUID/share references and conditional deployment claims; never assume CI exists.

Only `review-glm` and `review-deepseek` may request permitted runtime commands; `security-reviewer-mistral-large-4` is static-only. Development dbt uses the enabled runner with `--actor reviewer` and a separate session. Local Altimate helpers, fixture pytest and existing Guide validation require their documented approvals. Missing development isolation means runtime is blocked. Never use raw dbt, production execution, unapproved notebook execution, Guide publishing or CI deployment.

Record actual commands/results and source identity. Distinguish inspected implementer evidence from independently executed checks. End with **Required fixes** and **Suggestions**, including coverage gaps and passed/findings/blocked/not-run statuses. Never claim the final revision passed from an earlier run or that development verification proves production deployment.
