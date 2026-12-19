---
description: Run an independent Mistral Large 4 security and data-protection review.
agent: engineer
subagent: false
---

Load `opencode-review`, `.opencode/rules/data-access.md` and `.opencode/rules/data-protection.md`. Review the current Git diff and these paths: $ARGUMENTS

Launch only `security-reviewer-mistral-large-4` with the exact source revision and scope. Report security and privacy findings without editing source or running pipelines. State any runtime verification that remains blocked.
