# D:\.000_CUI — ComfyUI & Model Runtime Hub

## Portfolio Governance

| Field | Value |
|-------|-------|
| Surface ID | `SURFACE-000-AI` |
| Role | Runtime hub — ComfyUI runtime, shared Models, `models.db`, TTS/Audio (`D:\.000_CUI`; compat junction `D:\.000_AI`) |
| Metadata lab | `D:\.102_Chromatic_Tele` (`.01_Taxonomy`, `.70_NSFW_Pipeline`, `.75_Manual_Analysis`, `.74_Voice_Vault`, `.72_Lab_Scripts`, lab `.80_DBs/` — split 2026-12-01; see [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)) |
| Parent epic | EPIC-COMFY-008 |
| Governance hub | `e:/.12_ComftyUI-Harness/comfyui-harness-workflows` (REPO-COMFY) |
| Bridge doc | `.agents/governance/portfolio-bridge.json` |
| Surface map | `PROJECT_INDEX.json` |

## ChromaticTrees Compliance

This surface follows `CHROMATIC_TREES.md` for workstation layout. Governance hub at REPO-COMFY.

Central AI runtime hub and model store. All shared ComfyUI weights, inference runtimes (`ComfyUI-Art`, `LMStudio`, `Ollama`, `TTS`, `HuggingFace`), trainers (`tools/`), `models.db`, and `.80_DBs/audit_telemetry/` live here. Prompt analysis, taxonomy contracts, Voice Vault, and NSFW pipeline scripts moved to `D:\.102_Chromatic_Tele` on 2026-12-01.

**ComfyUI landing page:** [`COMFYUI_HUB.md`](COMFYUI_HUB.md) — read first for runtime vs git harness roles.  
**Asset inventory:** [`TECH_ASSETS.md`](TECH_ASSETS.md) — measured 2026-11-22; folder-by-folder live/dead verdicts, hardlink-aware space accounting, retirement tiers.  
**Model hosts:** [`MODEL_HOSTS.md`](MODEL_HOSTS.md) — the *tracked* Krea-2 host table (weights, quantisations, LoRA shelf, retired families).  
**HF hub cache:** [`docs/HF_CACHE.md`](docs/HF_CACHE.md) — **never** re-download `krea/Krea-2-Raw` into `HuggingFace\`; production weights stay in `Models\`.  
**Folder audit (delete / cache):** [`docs/FOLDER_HUB_AUDIT.md`](docs/FOLDER_HUB_AUDIT.md) — live vs retired verdicts for `archive/`, `Models/`, Comfy, caches, `tools/`.  
**Weekly hub maintenance:** [`docs/WEEKLY_MAINTENANCE.md`](docs/WEEKLY_MAINTENANCE.md) — scheduled `scripts/weekly_hub_maintenance.ps1` (caches, backup retention, `check_knowledge`, HF ban probe); task `000_AI_WeeklyHubMaintenance`.  
**This repo’s git plane:** [`docs/GIT.md`](docs/GIT.md) — governance-only; hooks at `.githooks/` (`core.hooksPath` set locally).  
**Knowledge gate:** [`docs/CI.md`](docs/CI.md) — `python scripts/check_knowledge.py` locally, GitHub Actions on push.  
**Repo consolidation:** skill `.agents/skills/repo-scaffold-dependency-evals/` — inventory, scaffold vs runtime, dependency evals, `docs/retired/` waves.  
**Harness workflow git (sibling):** `E:\.12_ComftyUI-Harness\comfyui-harness-workflows` (`REPO-COMFY`).  
**Optional Cline:** same spine as Cursor — [`docs/CLINE_WIRING.md`](docs/CLINE_WIRING.md) (not a second ops lane).

**Work recall (Screenpipe):** When resuming or explaining past work on this surface, use `.cursor/rules/screenpipe-recall.mdc` and `C:\Users\kas41\docs\SCREENPIPE_OPS.md` (capture must be on for *new* evidence).

## Key Paths

| Resource | Path |
|---|---|
| Models DB | `D:\.000_CUI\models.db` — backed up to `D:\.000_CUI\backups\` on session end |
| Checkpoints | `D:\.000_CUI\Models\checkpoints\` |
| LoRAs | `D:\.000_CUI\Models\loras\` |
| Taxonomy DB | `D:\.04_Prism\taxonomy.db` |
| HF auth token | `D:\.000_CUI\HuggingFace\token` — see `docs/HF_CACHE.md` |

## Critical Rules

### Hugging Face cache
Do **not** `hf download krea/Krea-2-Raw`. Krea-2 for ComfyUI is only under `Models\diffusion_models\Krea-2\`.
Hub cache is for auth + small auxiliary pulls, not duplicate base models.

### Checkpoint routing

**Read `MODEL_HOSTS.md` before choosing a checkpoint.** It is the tracked host table: all 17 Krea-2
weights at their real paths, the LoRA shelf counts, and the retired families. Do not restate it here.

- **Live image host: Krea-2** — `Models\diffusion_models\Krea-2\NSFW\` and
  `Models\diffusion_models\Krea-2\Official\`, shipped as GGUF / INT4 / NVFP4. LoRAs:
  `Models\loras\Krea2\` (155 weights, 36.86 GB).
- **Secondary realism: Z-Image Turbo** (`Models\diffusion_models\Z-Image\`). **Angle / pose:**
  Flux2-Klein 9B + 4B. `Models\diffusion_models\Qwen-Image\` is an empty placeholder — zero weights.
- Deep lane policy stays in `Models/CHECKPOINT_MASTER.md`; `Models/PIPELINE_CHECKPOINTS.json` is a
  generated mirror of the Art library, never a source.
- **SDXL / Pony / CyberRealistic family: purged 2026-11-22.** All 244 files (39.03 GB) were deleted
  from `Models\` after a verified quarantine round-trip; inventory only at
  `archive\retired_2026-11-22\MANIFEST.csv`. **Never** reference `ponyRealism_V23`,
  `CyberRealisticPony_*`, `cyberrealisticXL_*`, BSY XL or BSY Pony — all are gone, not merely idle.
- LoRA discovery is dynamic (LoRA Manager), so a LoRA's absence from a saved workflow is
  **not** evidence that it is unused.

### ComfyUI path format
Use **single backslash** in weight paths: `Krea2\realism\<lora>.safetensors`
Double backslash causes HTTP 400 errors in ComfyUI API.

### Python scripts
- Always `Path(__file__).resolve().parent` — never hardcoded `Path("D:/...")`
- Cross-project paths: use `.anchor` to get drive root then reconstruct

### Versioning
Always `grep VERSION` before setting any version constant — version constants rotate all seeds.

## Known Gotchas

- `validate_gold_seeds.py` is **CRP-only**, and CRP was retired 2026-11-22 — it can no
  longer validate anything against the current Krea-2 host
- Overlay JSONs have **no checkpoint field** — routing lives in SKILL.md and findings docs only
- `Colombian + genital vocab` = near-guaranteed sex act contamination; full NEG block required
- `"hood"` near genital context fires as hooded garment; use `VCH piercing, curved barbell piercing` only
- *(historical, kept for the lesson)* PR23 side/rear/doggy poses fired an outdoor prior — the
  NEG-token habit carries over to Krea-2, but PR23 itself is retired

## Key Scripts

Runtime-hub utilities live in `scripts/` (`audit_models.py`, `check_paths.py`, `check_knowledge.py`,
`check_hygiene.py`, `check_pytest.py`, weekly cache/maintenance scripts). Metadata-lab automation
and NSFW pipeline scripts moved on 2026-12-01 to `D:\.102_Chromatic_Tele`
(`.70_NSFW_Pipeline/scripts/` and `.72_Lab_Scripts/`; see [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)).

## Weekly maintenance

Machines that own `D:\.000_CUI` (compat junction `D:\.000_AI`) should have the **Sunday 03:00** task registered once:

```powershell
powershell -ExecutionPolicy Bypass -File .00_Starter_BATs\Install_Weekly_Hub_Maintenance.ps1
```

Agents doing hygiene work: read [`docs/WEEKLY_MAINTENANCE.md`](docs/WEEKLY_MAINTENANCE.md). Prefer the weekly job for `prune_hub_caches.ps1` / `measure_hub_folders.ps1`; do **not** fold weight deletes or `Models/` lane edits into that job. If the log shows a banned HF cache or new `check_knowledge` failures, fix in-session — do not ignore.

## Session Completion

When ending a session that changed tracked files and `origin` exists:

1. Run quality gates if docs or scripts changed — `python scripts/check_knowledge.py` (see [`docs/CI.md`](docs/CI.md))
2. Commit intentional changes
3. `git pull --rebase` → `git push` → confirm `git status` is clean and up to date
4. If DBs changed, run `backup_db.ps1` per [`COMFYUI_HUB.md`](COMFYUI_HUB.md)
