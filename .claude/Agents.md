# Agents

Project subagents for Claude Code in this repository. Claude Code loads an agent only from `.claude/agents/<name>.md`; this page is the index.

| Agent | File | Use it for | Skills |
|---|---|---|---|
| `cssp-portal-engineer` | [agents/cssp-portal-engineer.md](agents/cssp-portal-engineer.md) | End-to-end work on a portal module: backend service and route, Alembic migration, React screen, tests and browser check | `cssp-portal-dev` |

## Using an agent

- Ask Claude Code to use it by name, for example: "Use the cssp-portal-engineer agent to add a Contractor Licence history export."
- Each agent runs with the tools listed in its front matter, and follows the rules in its body and in the skills it lists.
- To add an agent, create `.claude/agents/<name>.md` with `name`, `description`, `tools` and (optionally) `skills` front matter, then add a row to the table above.
