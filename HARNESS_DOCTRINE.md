# Harness Doctrine — REPO-AI-ASSETS (D:.000_CUI)

Inherits the portfolio harness doctrine.

**Canonical:** `e:/.10_AI-project-management-harness/ai-project-management-harness/07_RESOURCES/HARNESS_DOCTRINE.md`

## Role: asset store

Local-first canonical storage for models, ComfyUI-Art runtime, scripts, and generation outputs. Git tracks contracts and scripts only — not binary weights.

## Material coverage

Ingestion scans, lineage, and Atlas contracts before archive expansion. Governance via `PROJECT_INDEX.json`, the `09_REGISTRY/` asset contracts, and PM harness validators.

GameArt checkpoint **findings** (lanes, challenge scores) are local under `ComfyUI-Art/library/` and mirrored to `Models/PIPELINE_CHECKPOINTS.json` — expand via challenge batches, not quarantine CSV guesses.

## Local entrypoints

- `COMFYUI_HUB.md` — runtime vs git roles (**start here**)
- `MODEL_HOSTS.md` — the *tracked* Krea-2 host table; the versioned answer to "which checkpoint"
- `AGENTS.md` — how to work in the `D:\.000_CUI` runtime hub; metadata lab & NSFW pipeline live at `D:\.102_Chromatic_Tele\AGENTS.md` (and `.70_NSFW_Pipeline/AGENTS.md`)
- `PROJECT_INDEX.json` — surface map
- `docs/CI.md` — knowledge gate (local + GitHub Actions)
- `Models/WORKING_MODEL.md` — Models-folder policy
