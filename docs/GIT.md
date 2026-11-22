# Git — D:\.000_AI (governance plane)

This tree is the **runtime hub**; git tracks **governance + pipeline code only**. Weights, galleries, matrices, and ComfyUI-Art live on disk (or in nested repos), not in this object store.

## What belongs in git

| Track | Examples |
|-------|----------|
| Hub docs | `AGENTS.md`, `COMFYUI_HUB.md`, `REPO_STATUS.md` |
| Registry | `PROJECT_INDEX.json`, `09_REGISTRY/` asset-ingestion contracts and reports |
| Pipeline code | `.70_NSFW_Pipeline/scripts/`, `comfyui_harness/` |
| Starters | `.00_Starter_BATs/` |
| Taxonomy contracts | `.01_Taxonomy/contracts/*.json` (not `_internal/` images) |
| Agent steering | `.cursor/rules/`, `.agents/` |
| Root `scripts/` | portfolio utilities |

## What must never be committed

- `Models/`, checkpoints, `*.safetensors`, `*.ckpt`, `*.db`
- `ComfyUI-Art/` (nested product repo with its own `.git`)
- `.90_Pipeline/` (alias junction **retired 2026-11-22**; ignore rule retained as a re-creation guard)
- Manual analysis corpora (`.75_Manual_Analysis/`, `manual_analysis/` matrices)
- Raster under ignored paths (see root `.gitignore`)

Full ignore list: [`.gitignore`](../.gitignore).

## Workflow (Matt / git-workflow)

1. **Branch:** `feat/<slug>`, `fix/<slug>`, `chore/<slug>` — lowercase, &lt;40 chars.
2. **Commits:** [Conventional Commits](https://www.conventionalcommits.org/) — `type(scope): imperative summary`, body explains *why*.
3. **Staging:** Prefer `git add <paths>` over `git add -A` unless the whole staged set is intentional.
4. **Hooks:** Never `--no-verify` unless you explicitly chose to skip checks that turn.
5. **Session end (when `origin` exists):** `git pull --rebase` → `bd dolt push` → `git push` → `git status` clean and up to date.

**Control-plane sibling:** harness workflows live at `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` (`REPO-COMFY`). Do not duplicate harness history into this repo.

## One-time setup on a new clone

```powershell
cd D:\.000_AI
git config core.hooksPath .githooks
# optional: bd prime   # beads context
```

Hooks: `.githooks/pre-commit` blocks weights/DBs and files &gt; 5 MB; chains to `.beads/hooks/*` when `bd` is installed.

## History note (2026-11-21)

Previous `.git` object store was removed (~246 GB checkpoint bloat). This repository started fresh with an empty history. Old blobs are not recoverable from git.

## Nested repos

- **`ComfyUI-Art/`** — separate git checkout; parent repo ignores the tree entirely.
- **`voice-vault/`** — lightweight metadata only at hub level; respect its own `.gitignore`.