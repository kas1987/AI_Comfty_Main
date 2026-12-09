# Git — D:\.000_CUI (governance plane)

This tree is the **runtime hub**; git tracks **governance + pipeline code only**. Weights, galleries, matrices, and ComfyUI-Art live on disk (or in nested repos), not in this object store.

## What belongs in git

| Track | Examples |
|-------|----------|
| Hub docs | `AGENTS.md`, `COMFYUI_HUB.md`, `REPO_STATUS.md`, `docs/retired/2026-12-01_lab-split.md` |
| Registry | `PROJECT_INDEX.json`, `09_REGISTRY/` asset-ingestion contracts and reports |
| Starters | `.00_Starter_BATs/` |
| Agent steering | `.cursor/rules/`, `.agents/` |
| Root `scripts/` | runtime-hub utilities (`audit_models.py`, `check_*.py`, weekly maintenance) |

> **Split note (2026-12-01):** Metadata-lab trees (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `voice-vault/`, `ci/quarantine/`, lab `scripts/`) now live in their own git repository at `D:\.102_Chromatic_Tele` and are untracked + gitignored here.

## What must never be committed

- `Models/`, checkpoints, `*.safetensors`, `*.ckpt`, `*.db`
- `ComfyUI-Art/` (nested product repo with its own `.git`)
- Moved metadata-lab trees (`.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `voice-vault/`, `.90_Pipeline/`)
- Telemetry DBs & weights under `.80_DBs/`, `.gitignore` raster rules

Full ignore list: [`.gitignore`](../.gitignore).

## Workflow (Matt / git-workflow)

1. **Branch:** `feat/<slug>`, `fix/<slug>`, `chore/<slug>` — lowercase, &lt;40 chars.
2. **Commits:** [Conventional Commits](https://www.conventionalcommits.org/) — `type(scope): imperative summary`, body explains *why*.
3. **Staging:** Prefer `git add <paths>` over `git add -A` unless the whole staged set is intentional.
4. **Hooks:** Never `--no-verify` unless you explicitly chose to skip checks that turn.
5. **Session end (when `origin` exists):** `git pull --rebase` → `git push` → `git status` clean and up to date.

**Control-plane sibling:** the harness workflows repo (`REPO-COMFY`) was **retired 2026-12-04**; `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` does not exist, and the quarantine it was moved to is gone too — no copy remains on D: or E: as of 2026-12-09. Do not duplicate harness history into this repo.

## One-time setup on a new clone

```powershell
cd D:\.000_CUI
git config core.hooksPath .githooks
```

Hooks: `.githooks/pre-commit` blocks weights/DBs and files &gt; 5 MB.

## History note (2026-11-21)

Previous `.git` object store was removed (~246 GB checkpoint bloat). This repository started fresh with an empty history. Old blobs are not recoverable from git.

## Nested repos

- **`ComfyUI-Art/`** — separate git checkout; parent repo ignores the tree entirely.
- **Metadata lab (`D:\.102_Chromatic_Tele`)** — separate repository created 2026-12-01 (holds `.70_NSFW_Pipeline/`, `.74_Voice_Vault/`, `.01_Taxonomy/`, `.72_Lab_Scripts/`).