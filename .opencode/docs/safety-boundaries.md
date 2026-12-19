# OpenCode safety boundaries — user action register

This document separates configuration guardrails from controls that require user, administrator, CI or organizational enforcement. Reading it is not evidence that those controls are correctly configured.

## 1. Agent choice is not a security boundary

Build (Mistral 5 Nano) is the quick path and cannot launch subagents. Engineer (Mistral 5 Flash) has the same standard edit, shell, read, web, MCP and question permissions, plus permission to launch the three reviewers. Engineer is intended for complex or tracked work and coordinates independent reviews.

Because their implementation permissions are intentionally aligned, choosing Build can bypass Engineer's review **workflow**. Prompts and agent names cannot enforce mandatory review. Build's shared edit-ask permission also means the `analysis/**` notebook convention is not an edit boundary. Plan is read-only for project/source files, permits read-only Git commands and writes only under `~/.opencode/plan/**`; Ask denies edit, shell, execute and subagent actions.

**User action:** Use Engineer for complex or tracked changes. Enforce mandatory correctness or security review through protected branches, CODEOWNERS, PR rules and CI. Require human security review for high-risk changes. Treat every Build result without a review as explicitly unreviewed.

## 2. Global configuration affects every project

`~/.config/opencode/` supplies global agents, commands, skills, instructions and permission rules. Project configuration does not simply replace all global rules; permission lists can append and merge. The global directory also contains service state such as `service.json`.

**User action:** Decide whether this global Fido-oriented overlay should remain machine-wide. Test from a neutral directory as well as the repository. Inspect merged effective permissions with `opencode debug agents`. Move project-specific instructions back under the repository if other projects should not inherit them.

## 3. Permission rules and shell patterns are not OS isolation

V2 permission rules are ordered and the last matching rule wins; agent rules append after shared rules. Saved **Allow always** approvals are project-scoped. `external_directory: *` is set to `ask`, restoring the V1 outside-project prompt. Explicit allows are limited to global OpenCode config, agent, command, rule, skill, docs and tools paths; other external paths still ask. Read denies cover absolute and relative `service.json` paths, SSH/cloud credential paths, PEM/key files, Git/package credentials and `.tgz` archives.

`service.json` is mode 600 and owned by `zak:zak`, but an agent running as `zak` can still read it unless the agent read deny applies. A reviewer reported a plaintext password field; the value was not inspected. The user reported rotating the credential on 2026-12-19, but rotation was not independently verified.

Shell commands run with the host user's filesystem, process and network authority, and command scanning is best effort. Broad content-reading allows such as `head*` or `grep*` could bypass read denies—for example, `head .env`—so those allows were removed. Remaining test/formatter and read-only Git allowances can still read project data. Code Mode `execute` is approval-gated for Build/Engineer and denied for Plan, Ask and reviewers. Automation routes require separate review.

**User action:** Keep the rotated `service.json` credential in a protected store and verify that old authenticated sessions were signed out; do not rely on `chmod 600` to block an agent running as the same user. Review shared, global, project and agent rules together, including saved approvals. Avoid blanket shell approval and OpenCode auto-approve for runtime work. Inspect compound commands, scanner warnings, Code Mode and automation routes. Use a dedicated OS account, container or VM with only required credentials mounted when strong isolation is needed. Restore temporary config-edit approvals to their original denies after maintenance.

## 4. Production identity and credential removal require verification

Production credentials belong only in protected CI. A development identity must be separate, with writes limited to its own development databases and read-only access to approved production shares. Another token for the same production identity is not a development boundary.

**User action:** Remove production variables, cached authentication, profiles, browser sessions, secret-manager access and mounted credentials from the agent environment without printing their values. Restart OpenCode, its persistent service and affected MCP processes after credential changes. Ask an administrator to verify live identity, grants and admin/impersonation capabilities. Never attempt destructive production writes as a deny test.

## 5. The dbt runner is an accident guardrail, not a sandbox

The shared runner rule is a default deny. Build, Engineer, `review-glm` and `review-deepseek` have agent-specific `ask` exceptions so they may request the runner after user verification; other agents remain denied. `security-reviewer-mistral-large-4` is static-only and has no runner exception. The layout-specific patterns `python .opencode/tools/dbt/run.py*` and `python tools/dbt/run.py*` are intentional: V2 `*` matches `/`, and exact-string regression tests pin the default deny and named-role ask effects for both layouts. The policy file remains unchanged and disabled until the user supplies an absolute `DBT_AGENT_CONFIG` policy and a user-managed `MOTHERDUCK_AGENT_DEV_TOKEN`.

Enabled and boundary-verified flags are acknowledgements, not live proof of safe grants. dbt macros, Python models, packages, hooks, network calls and filesystem access can still execute project code. Compile and test can query or write.

**User action:** Follow `setup-dbt-safety.md`: inspect routing, hooks, macros, packages and Python models; use a reviewed executable and exact `agent_dev_*` database; dry-run first; approve bounded selectors; and use separate implementer/reviewer sessions. Never ask an agent to enable or edit the policy. Trigger security review for runner or identity changes.

## 6. MotherDuck, notebooks and exports need separate approval

MotherDuck is the only configured MCP, using the V2 `disabled: false` server field. Catalog/Guide metadata is readable, read-only `query` requires approval, and mutations remain denied. MCP authentication does not authenticate a marimo notebook. A SQL `LIMIT` bounds returned rows, not necessarily bytes scanned or cost.

**User action:** Manage authentication outside chat, approve bounded query scope and cost, and use read-only credentials as the real enforcement boundary. Approve notebook runtime, live connections, local uploads and exports separately. Never retry a denied query through Python, dlt, Ibis, VegaFusion, DuckDB CLI, Code Mode or shell.

## 7. Guide publication requires verified CI

Canonical Guides live in `transformation/guides/` when present. Publication or reconciliation requires an inspected project PR/CI implementation; missing implementation means blocked. Agents must not push, delete, sync or mutate remote Guides. A Git merge does not prove that dbt production behavior or Guide publication deployed.

Inspection on 2026-12-19 found no `.github/` directory and no Guide Make targets in this checkout; only `warehouse-overview/guide.md` and `.gitkeep` were present. Therefore no Guide CI control is claimed as effective here.

**User action:** Supply and inspect the actual metadata, Makefile targets, validation/sync scripts and workflow. Protect main, deployment workflows and production environments where they exist. Review UUID preservation, Git-SHA `external_id`, first-publish ID write-back and first-sync inventory. Coordinate model deployment with Guide wording and observe actual CI/publication status before reporting completion.

## 8. Personal data and model providers require organizational controls

Prompts, PR descriptions, notebooks, logs, fixtures, exports and Guide bodies can disclose personal data to model providers or other recipients. The UK GDPR rules are engineering guardrails, not legal advice, a DPIA, lawful-basis analysis or an Article 30 record. The security reviewer is advisory and static-only.

**User action:** Confirm purpose, lawful basis, controller/processor roles, minimisation, retention, deletion and rights-request handling with the data owner. Review model-provider processing, retention and acceptance of beta models. Use synthetic fixtures and aggregates, avoid personal data in prompts, and obtain human security/privacy review for sensitive flows.

## 9. Git ignore is not access control or backup

Root `analysis/` is personal scratch and `.analysis/` holds engineering evidence. Ignoring them does not encrypt, back up or prevent shell/project-code access. Evidence logs can contain compiled SQL, data or sensitive output; the dbt runner's literal-token redaction is not a general secret scanner.

**User action:** Do not stage or publish these directories wholesale. Agree retention, deletion and backup arrangements separately. Review logs and exports before sharing and keep row-level dumps out of PRs and Guides.

## 10. Independent reviewers still need isolated evidence

Reviewers cannot edit source. Only `review-glm` and `review-deepseek` may request approved tests or dbt commands, which can write development databases and artifacts. `security-reviewer-mistral-large-4` is static-only. Different models provide diverse findings, not independent organizational approval, and reviewers inherit the same user-controlled environment.

**User action:** Inspect code before approving execution, use separate reviewer sessions/schemas and bind reports to the exact source digest. Require a targeted recheck after fixes. Do not treat development success, one reviewer's approval or a security scan as production verification.

## 11. Backup and recovery remain operator responsibilities

OpenCode configuration is code and security policy. Temporary backup directories are not durable backups, and Git ignore does not protect global configuration or service state.

**User action:** Keep a durable, access-controlled backup of repo and global configuration before maintenance. Record the source revision and restored permission state. Test recovery and agent discovery after restores; never restore credentials or secret-bearing service state into an untrusted environment.

## 12. Review access and evidence quality need explicit preconditions

A review is complete only when the reviewer actually inspects the current source. Permission prompts, denied shell commands and interrupted sessions can limit coverage; an acknowledgement or empty glob result is not a review.

**User action:** Before dispatch, confirm that reviewers can read the repo config, global config and at least one agent definition. Require an immediate explicit access-blocked report when those reads fail. Treat backup comparison as optional evidence: if backup access is blocked, record that limitation and continue reviewing current source rather than returning an empty report. Coordinators should wait for reports without polling or sending acknowledgement requests that curtail the review. Any targeted recheck needs fresh approval and a new source digest.
