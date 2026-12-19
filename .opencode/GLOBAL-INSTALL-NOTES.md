# Global install and consolidation notes

## Discovery layout

OpenCode V2 discovers global definitions at the top level of `~/.config/opencode/`, not under a nested `.opencode/` directory:

| Kind | Global path |
|---|---|
| Agents | `~/.config/opencode/agents/*.md` |
| Commands | `~/.config/opencode/commands/*.md` |
| Skills | `~/.config/opencode/skills/<id>/` |
| Plugins | `~/.config/opencode/plugins/*.js` |
| Rules | Loaded by reference, not auto-discovered |

Project definitions remain under the repository's `.opencode/` directory. Project and global permissions can merge, so inspect effective rules rather than assuming project settings replace global ones.

## Current configuration

The repo and global `opencode.json` files use V2 `permissions`, `agents` and `mcp.servers` forms. Agent frontmatter uses V2 `permissions` with `shell` and `subagent` actions. Plan files remain under `~/.opencode/plan/`.

Primary agents are Build (`mistral/mistral-5-nano`), Engineer (`mistral/mistral-5-flash`), Plan and Ask. Engineer alone can launch `review-glm`, `review-deepseek` and `security-reviewer-mistral-large-4`. General and Explore are disabled. Build and Engineer share standard implementation permissions; agent choice is not a security boundary.

## Global caveats

- Global agents, commands, skills, instructions and permission defaults apply in every project. Review them from a neutral directory as well as the Fido repository.
- Global `AGENTS.md` is loaded as instructions for all projects. Keep it generic; repository-specific conventions belong in the repository's own `AGENTS.md`.
- Protected config edit denies are intentional. Temporarily change them only for reviewed maintenance and restore them afterward.
- Global V2 tests live at `~/.config/opencode/tools/config/test/test_global_config.py`. Older migration and inventory helpers can still assume the project-overlay layout; inspect their path assumptions before use.
- Temporary backup directories are not durable backups. Keep an access-controlled recovery copy and record the source revision.

## Verify

```bash
opencode reload
opencode debug agents
opencode plugin list
```

Confirm the four primary agents and three reviewers, their model pins, disabled General/Explore agents and merged safety permissions. Use new sessions or explicitly reselect models after model changes. See `docs/safety-boundaries.md` for remaining user/admin actions.
