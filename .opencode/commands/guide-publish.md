---
description: Prepare a Guide PR/CI deployment handoff; never publish locally.
agent: engineer
subagent: false
---

This command does NOT publish. Read the diff, validation evidence and known CI status for $ARGUMENTS. If a project main-branch CI implementation is present and verified, explain that it owns publication and reconciliation; otherwise report publication as blocked or unverified. Report missing IDs or first-deploy inventory gates and request the normal reviewed PR/merge process where supported. Do not push, merge, run workflows, call Guide mutations or execute guides-push/sync.sh. Never report a deployment without observed evidence.
