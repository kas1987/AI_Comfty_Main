# Cline wiring — `D:\.000_AI`

**As of 2026-11-30.** Cline runs in **VS Code / VS Code Insiders** on this workstation. This doc is the tracked map; workspace files live in [`.clinerules/`](../.clinerules/) and [`.cline/`](../.cline/).

## Layer model

```text
User-global (any folder open on D:)
  ~/Documents/Cline/Rules/d-stack-agent-surface.md
  ~/.cline/rules/                    (optional extras)
  ~/.agents/AGENTS.md                (user adapter; may mirror ~/AGENTS.md)

Workspace (open D:\.000_AI)
  .clinerules/*.md                   → auto-loaded rules (Cline Feature: Rules)
  .cline/skills/<id>/SKILL.md        → skill discovery (pointers only)
  AGENTS.md, COMFYUI_HUB.md, docs/   → same as Cursor/Codex

Canonical skills (edit here)
  .agents/skills/<id>/SKILL.md
```

**Rule:** Never fork playbook text into `.cline/skills/` — one paragraph pointer to `.agents/skills/`.

## First-time setup (checklist)

1. Open folder `D:\.000_AI` (or multi-root: `.000_AI` + `.101_Persona_Metadata_Atlas` for gallery tasks).
2. Install **Cline** extension.
3. Provider: **ClinePass** or BYOK; model e.g. `mimo-v2.5` for volume CLI work.
4. Copy global rule if missing:
   ```powershell
   Copy-Item "D:\.000_AI\.clinerules\d-stack-agent-surface.md" "$env:USERPROFILE\Documents\Cline\Rules\d-stack-agent-surface.md" -Force
   ```
5. Read cross-tool bridge: [`C:/Users/kas41/docs/D_STACK_AGENT_SURFACE.md`](file:///C:/Users/kas41/docs/D_STACK_AGENT_SURFACE.md).
6. Auto-approve: **Read**, **Edit**, **Execute** for repetitive gallery-org passes (user choice).

## Skills available (pointers)

| Skill | Canonical | Cline pointer |
|-------|-----------|---------------|
| Atlas gallery org | [`.agents/skills/atlas-gallery-organize/`](../.agents/skills/atlas-gallery-organize/SKILL.md) | [`.cline/skills/atlas-gallery-organize/`](../.cline/skills/atlas-gallery-organize/SKILL.md) |
| Repo / scaffold / dependency evals | [`.agents/skills/repo-scaffold-dependency-evals/`](../.agents/skills/repo-scaffold-dependency-evals/SKILL.md) | [`.cline/skills/repo-scaffold-dependency-evals/`](../.cline/skills/repo-scaffold-dependency-evals/SKILL.md) |

Cursor uses the same canonical + [`.cursor/skills/`](../.cursor/skills/) pointers.

**Activation phrase:** “Follow the atlas-gallery-organize skill; status for `<slug>`.”

## Workspace rules (`.clinerules/`)

| File | When it loads |
|------|----------------|
| [`d-stack-agent-surface.md`](../.clinerules/d-stack-agent-surface.md) | Any Comfy / pipeline / mutex task on D: |
| [`01-atlas-gallery-org.md`](../.clinerules/01-atlas-gallery-org.md) | Atlas `galleries/`, `atlas_gallery_organize.py`, lane review |

Do not add pony-era queue or Matrix Hub `:8791` instructions — see [`CURRENT_STACK.md`](CURRENT_STACK.md).

## Hooks

Cline **file hooks** (`.clinerules/hooks/`) are optional. Official docs note weak Windows support for extensionless hooks. This repo does **not** require hooks for gallery org; use `--dry-run` + `status` subcommands instead.

## Drift control

| If you change… | Also update… |
|----------------|--------------|
| `.agents/skills/*/SKILL.md` | Pointer one-liners in `.cline/skills/*/SKILL.md` (if behavior/name changed) |
| Stack surfaces (ports, retired tools) | `.clinerules/d-stack-agent-surface.md`, `~/Documents/Cline/Rules/d-stack-agent-surface.md`, `D_STACK_AGENT_SURFACE.md` |
| New project skill | Add `.agents/skills/<id>/`, pointer under `.cline/skills/<id>/`, row in this doc |

## Related

- [`docs/AGENT_SURFACE.md`](AGENT_SURFACE.md) — mutex, Art HTTP, printed CLIs  
- [`COMFYUI_HUB.md`](../COMFYUI_HUB.md) — ports and launchers  
- [`docs/MANUAL_ANALYSIS_RELIANCE.md`](MANUAL_ANALYSIS_RELIANCE.md) — matrix / cookbooks on `.75_Manual_Analysis`