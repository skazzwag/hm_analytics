# Workflow map

## Choose the lightest suitable path

**Quick implementation or personal investigation:** use Build, `/explore` or `/notebook`. Build can read applicable repository instructions and load any needed rule or skill, but cannot launch subagents. Local files in root `analysis/` remain Git-ignored personal scratch and receive no automatic independent review. Warehouse queries, notebook execution and exports retain separate approvals. Report `Independent review: not run` when applicable.

**Read-only question or plan:** use Ask for Q&A or Plan for investigation and implementation design. `/guide-read` uses Ask; `/new-model` and `/new-pipeline` use Plan. Neither path implements or delegates.

**Complex or tracked engineering:** use Engineer after the scope is approved. This includes promoting analysis into tracked source, cross-layer changes, ADRs, canonical Guides and sensitive work. Engineer has the same standard implementation permissions as Build and coordinates independent review before reporting completion.

## Engineer review workflow

1. Record the exact Git revision, working-tree digest, approved scope, acceptance criteria, target environment and evidence pointers.
2. Load `opencode-review` and launch `review-glm` and `review-deepseek` in parallel with identical briefs. Do not share their findings with each other.
3. Add `security-reviewer-mistral-large-4` for credentials, personal data, access/sharing, reverse ETL exports, MotherDuck identities, the dev runner, Docker/CI/deployment, dependencies, hooks or dbt packages.
4. Synthesize Required fixes and Suggestions without hiding disagreements. Reviewers never edit source. Fixes stay within the approved implementation scope.
5. Report whether the final revision was reviewed. Source changes invalidate earlier evidence; targeted rechecks need explicit approval.

`/review`, `/guide-review` and `/review-security` select Engineer in the current session and then launch the appropriate reviewers. Build does not trigger reviews automatically.

## Context and data quality

Read only applicable files under `.opencode/rules/` and load the matching skill when needed. Build and Engineer share implementation quality responsibilities across `ingestion/` and `transformation/`; there are no implementation handoff roles. Ingestion and transformation contracts must state what each side verifies.

Use marimo for substantive analysis and Altair for every chart. Keep personal work in root `analysis/`; use `.analysis/` for approved engineering evidence. Neither Git-ignored directory is an access control, backup or automatic CI input.

## Runtime, Guides and deployment

Direct dbt and production execution remain denied. Build, Engineer, `review-glm` and `review-deepseek` may only request the disabled-by-default development runner after the user verifies the separate development identity and boundary. `security-reviewer-mistral-large-4` is static-only. The wrapper is not a sandbox.

Canonical Guides remain Git-authored under `transformation/guides/` when present; Engineer checks Guide impact after modeling or DQ work. Publication requires a verified project PR/CI implementation, and missing implementation means blocked. No agent publishes locally. Source preparation, static checks, development runtime, final review, deployment and observed Guide publication are separate statuses.

See `safety-boundaries.md` for the controls that require user, administrator, CI or organizational action.
