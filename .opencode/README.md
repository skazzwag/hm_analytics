# OpenCode data-platform configuration

This repository uses four primary agents and three review-only subagents. Skills and rules remain available on demand; they are not preloaded and grant no execution permission.

## Primary agents

| Agent | Model | Use |
|---|---|---|
| **Build** | `mistral/mistral-5-nano` | Default quick implementation and local analysis. Full access to applicable instructions, rules and skills. No subagent launching or automatic independent review. |
| **Engineer** | `mistral/mistral-5-flash` | Complex or tracked data-platform work. The same standard permissions as Build, plus review coordination. |
| **Plan** | Session default | Read-only project investigation/planning, read-only Git commands, and writes only under `~/.opencode/plan/**`. |
| **Ask** | `mistral/zai-glm-5-3#high` | Read-only codebase and warehouse Q&A. |

Build and Engineer intentionally share implementation permissions. Agent choice is a workflow convention, not a security boundary; use PR/CI controls for mandatory review.

## Independent reviewers

Engineer can launch only:

- `review-glm` — `mistral/zai-glm-5-3-flash#high`
- `review-deepseek` — `mistral/deepseek-v4-1-flash-1017#high`
- `security-reviewer-mistral-large-4` — `mistral/mistral-large-4`, for sensitive changes or `/review-security`

Reviewers cannot edit source or launch nested subagents. Only `review-glm` and `review-deepseek` may request approved tests or development dbt commands, which can write development artifacts and databases; runtime approval and isolation remain separate. `security-reviewer-mistral-large-4` is static-only and cannot request runtime.

## Workflows

- **Quick/local:** select Build or use `/explore` and `/notebook`. No automatic independent review; the result must say so.
- **Complex/tracked:** use `/new-model` or `/new-pipeline` for Plan, then Engineer for implementation. Engineer loads `opencode-review` and launches GLM and DeepSeek in parallel, adding Mistral Large for security triggers.
- **Read-only:** use Plan or Ask. `/guide-read` uses Ask.
- **Review on demand:** `/review`, `/guide-review` and `/review-security` select Engineer and run in the current session before launching reviewers.

See `docs/workflows.md` for details and `docs/safety-boundaries.md` for the user/admin action register.

## Context and safety

Read only applicable files under `.opencode/rules/` and load the matching skill when the task reaches it. MotherDuck is the only configured MCP. Direct dbt, production execution, secret reads, force-push and local Guide publication remain denied or approval-gated; remote Guide publication requires verified project CI. The dbt runner policy is unchanged and disabled by default; named agent rules make runner requests approval-gated rather than universally denied.

The global `~/.config/opencode/` directory now contains only OpenCode platform state and generic permissions. Project agents, commands, skills and rules are defined locally in `.opencode/`; review the merged effective permissions regularly.

## Verification

```bash
opencode reload
opencode debug agents
uv run pytest -q .opencode/tools/config/test
```

Use new sessions or explicitly reselect models after changing agent model pins; existing sessions can retain their previous model.
