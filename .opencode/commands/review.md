---
description: Run independent GLM and DeepSeek reviews, adding security review for sensitive changes.
agent: engineer
subagent: false
---

Load `opencode-review`. Review the current Git diff and these additional paths when supplied: $ARGUMENTS

Record the exact source revision and scope. Launch `review-glm` and `review-deepseek` in parallel with identical briefs. Add `security-reviewer-mistral-large-4` when the change touches credentials, personal data, access, exports, deployment, CI, dependencies, hooks or the dbt runner. Do not share findings between reviewers. Synthesize Required fixes and Suggestions without editing source, and state whether the final revision was reviewed.
