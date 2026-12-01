# Cline — optional adapter (not primary ops)

**As of 2026-11-30.** How you operate on this stack:

| Role | Harness | Instructions |
|------|---------|----------------|
| **Primary** | **Cursor** / **T3 Code** | Repo [`AGENTS.md`](../AGENTS.md), [`docs/AGENT_SURFACE.md`](AGENT_SURFACE.md), [`.agents/skills/`](../.agents/skills/), `~/.cursor/rules/d-stack-agent-surface.mdc` |
| **Optional** | Cline in VS Code | Same spine — one workspace rule + skills path below |

Do **not** maintain parallel Cline playbooks (provider picks, gallery stage ladders, auto-approve recipes). Those drifted; skills and `AGENT_SURFACE` are canonical.

## If Cline is installed

1. Workspace root: `D:\.000_CUI` (compat `D:\.000_AI`; multi-root + Atlas only when a gallery task needs profile paths).
2. Workspace rule: [`.clinerules/00-repo-spine.md`](../.clinerules/00-repo-spine.md) (auto-loaded).
3. Skills: read **`.agents/skills/<id>/SKILL.md` directly** — activation is “follow `<id>` skill”.
4. Global cross-tool bridge: [`C:/Users/kas41/docs/D_STACK_AGENT_SURFACE.md`](file:///C:/Users/kas41/docs/D_STACK_AGENT_SURFACE.md) (keep in sync with Cursor rule).

### `.cline/skills/` (legacy convenience)

Short pointer files so older Cline configs that expect `.cline/skills/` still resolve. **Do not edit playbooks there** — only [`.agents/skills/`](../.agents/skills/).

No `ClinePass` / model routing docs in-repo; use your provider settings locally.

## Removed / stale (do not restore)

- Per-task `.clinerules/01-*.md` duplicates of skills  
- Copy-to-`~/Documents/Cline/Rules/` as a second SoT (optional one-liner global OK)  
- Matrix Hub `:8791`, pony queue CLIs, Cline hooks on Windows for gallery org  

## Related

- [`docs/CURRENT_STACK.md`](CURRENT_STACK.md)  
- [`COMFYUI_HUB.md`](../COMFYUI_HUB.md)  
- Cursor: [`docs/AGENT_SURFACE.md`](AGENT_SURFACE.md) § Cursor workspace