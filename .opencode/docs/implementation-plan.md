# Consolidated agent implementation

## Target structure

- Build (`mistral/mistral-5-nano`) is the default quick primary agent, with no subagent access or automatic review.
- Engineer (`mistral/mistral-5-flash`) is the complex/tracked primary agent, with the same standard implementation permissions as Build plus access to three reviewers.
- Plan and Ask remain read-only primary agents.
- `review-glm`, `review-deepseek` and `security-reviewer-mistral-large-4` are source-read-only subagents.
- General and Explore are disabled; no implementation specialist roles remain.

## Context model

Rules and skills are selected by task rather than agent role. Root `analysis/` remains Build's Git-ignored quick workspace; `transformation/` and `ingestion/` can be changed by Build or Engineer within their shared approved permissions. Engineer coordinates dual correctness review and risk-triggered security review for complex or tracked work.

## Safety model

Shared V2 permission rules preserve secret, direct-dbt, force-push, production and Guide-publication boundaries. Build and Engineer may only request the separately enabled development runner. Agent choice is not a security boundary; mandatory review requires PR/CI enforcement. The user/action register is in `safety-boundaries.md`.

## Verification expectations

Static tests cover agent inventory, model pins, command targets, permission parity, reviewer restrictions, safety denies and stale active routing. `opencode debug agents` checks actual discovery from the repository and a neutral directory. Development dbt, warehouse queries, notebook execution, deployment and Guide publication are not implied by static success.
