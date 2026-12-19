---
description: Create or update a marimo analysis notebook using Altair.
agent: build
subagent: false
---

Build or update the notebook for: $ARGUMENTS

Load `marimo-build-notebook`. For an explicitly approved live interactive session, also load `marimo-pair`; never start a server or execute cells without approval. Keep all charts in Altair and all output under root ignored `analysis/`; do not stage or commit this workspace. No automatic independent review applies to these local drafts; state that status in the result.

Validate source statically using the installed project tools. Do not start a server, execute remote queries, install dependencies or export data merely because the notebook was requested. Return file paths and precise validation/execution status.
