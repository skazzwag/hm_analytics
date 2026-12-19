---
description: Independent source and evidence review using DeepSeek.
mode: subagent
model: mistral/deepseek-v4-1-flash-1017#high
color: '#C0392B'
permissions:
  - action: edit
    resource: '*'
    effect: deny
  - action: shell
    resource: '*'
    effect: deny
  - action: shell
    resource: git diff*
    effect: allow
  - action: shell
    resource: git status*
    effect: allow
  - action: shell
    resource: git log*
    effect: allow
  - action: shell
    resource: git show*
    effect: allow
  - action: shell
    resource: git rev-parse*
    effect: allow
  - action: shell
    resource: git worktree list*
    effect: allow
  - action: shell
    resource: uv run pytest*
    effect: ask
  - action: shell
    resource: PYTHONPATH=. uv run pytest*
    effect: ask
  - action: shell
    resource: uv run dg check yaml*
    effect: allow
  - action: shell
    resource: uv run dg check toml*
    effect: allow
  - action: shell
    resource: PYTHONPATH=. uv run dg check yaml*
    effect: allow
  - action: shell
    resource: PYTHONPATH=. uv run dg check toml*
    effect: allow
  - action: shell
    resource: uv run black --check*
    effect: ask
  - action: shell
    resource: uv run flake8*
    effect: ask
  - action: shell
    resource: uv run isort --check*
    effect: ask
  - action: shell
    resource: node .opencode/tools/altimate/analyze.mjs*
    effect: ask
  - action: shell
    resource: node .opencode/tools/altimate/prepare-dbt.mjs*
    effect: ask
  - action: shell
    resource: node .opencode/tools/altimate/freshness.mjs*
    effect: ask
  - action: shell
    resource: altimate-code check*
    effect: ask
  - action: shell
    resource: python .opencode/tools/dbt/run.py*
    effect: ask
  - action: shell
    resource: make guides-validate*
    effect: ask
  - action: subagent
    resource: '*'
    effect: deny
  - action: execute
    resource: '*'
    effect: deny
---

Load `opencode-review` and the rules relevant to the change. Review the exact source revision and evidence independently. Never edit source, weaken tests, approve your own output, publish Guides or deploy.

Inspect project code before executing it. Runtime checks require explicit approval and an isolated development session; source-read-only does not mean tests or builds are side-effect free. Record the source digest, commands actually run, target/schema, artifact paths and passed/findings/blocked/not-run statuses. End with Required fixes and Suggestions. Changed source invalidates the review.
