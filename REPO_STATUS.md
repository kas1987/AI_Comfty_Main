# Repo Status — AI Asset Store

| Field | Value |
|-------|-------|
| **Status** | `ACTIVE` / **PUBLISHED** |
| **Registry ID** | `REPO-AI-ASSETS` |
| **Role** | Canonical ComfyUI-Art runtime, shared Models, GameArt library (not a git product repo) |
| **Local path** | `d:/.000_AI` |
| **Updated** | 2026-11-22 |
| **Git** | Local `main` tracks `origin/chore/governance-baseline` (GitHub's default HEAD). `origin/main` also exists and now matches local HEAD. A separate `origin/Main` branch holds an unrelated 2-commit upload lineage. See [`docs/GIT.md`](docs/GIT.md), ADR [`docs/adr/0001-fresh-git-baseline.md`](docs/adr/0001-fresh-git-baseline.md) |
| **Remote** | `https://github.com/kas1987/AI_Comfty_Main.git` |

## Rules

1. Git tracks governance and scripts only — no model weight commits (`docs/GIT.md` + `.githooks/pre-commit`).
2. **Active Art:** `Start_ComfyUI_Art.bat` / `ComfyUI-Art` — live outputs under `D:\.000_AI_Studio_Lib\media\.01_StudioShoot`. The `.20_Matrix_Seeds/` tree is **partly retired**: `_OUT/` PNGs were wiped 2026-10-28 and `MATRIX_SEEDS_OUT` in `db_paths.py` already points at `.01_StudioShoot`; `keepers/` is gone and nothing recreates it. But `.20_Matrix_Seeds/char_lora_datasets/` is *still* the configured char-LoRA export root (`export_char_lora_candidates.py:44`) and is recreated by `mkdir(parents=True)` on the next export. `archive/.01_OUT/` is history only.
3. Checkpoint roles/scores: `ComfyUI-Art/library/` + `Models/PIPELINE_CHECKPOINTS.json`.
4. Buried pipeline / archives: `.70_NSFW_Pipeline/` (rules in its `AGENTS.md`) — never copy into harness git repos.
5. March Models quarantine/allowlist meta: **moved off-tree** 2026-11-22 → `D:\_QUARANTINE_2026-11-22_tier1\models-docs\` (`MODEL_RATIONALIZATION_BASELINE_2026-03-23.md`, `MODEL_CATALOG.json`, `ARCHIVE_REVIEW_2026-10.md`). `Models/_archive_meta/` no longer exists. Not active policy.
6. **Root files only:** hub docs (`COMFYUI_HUB.md`, `AGENTS.md`, …), `models.db`, `backup_db.ps1`, workspace JSON. No `_tmp_*.py` (see `archive/root_scratch_2026-11-21/`).

## Current generation stack (2026-11-22)

| Role | Host | Where |
|---|---|---|
| Primary image host | **Krea-2** — NSFW + Official, as NVFP / GGUF / INT | `Models\diffusion_models\Krea-2\` |
| Secondary realism | **Z-Image Turbo** | `Models\diffusion_models\Z-Image\` |
| Angle / pose | Flux2-Klein 9B + 4B | `Models\diffusion_models\Flux2-Klein\` |
| LoRAs | 155 weights, 36.86 GB | `Models\loras\Krea2\{.01_NSFW,archetype,characters,style}` |
| Audio | minimax-music3 | `Models\diffusion_models\minimax-music3\` |

**Retired:** the entire SDXL / Pony / CyberRealistic family — 244 files, 39.03 GB, purged 2026-11-22
after a verified quarantine round-trip. Wan i2v/t2v retired 2026-10-28. Nothing in the repo runs
SDXL any more; treat any workflow citing it as documentation, not a runnable graph.

**Prompt settings that carry over** (`.70_NSFW_Pipeline/agents/research/2026-11-22-photoreal-nsfw-checkpoints.md`):
turbo with `er_sde` or euler + `simple`, 8–10 steps, 2–2.5 MP; SNOFS and Realism Engine around
0.4–0.6; prompt "photo of", not "photorealism".

## Verification

```bash
# Art library + Models mirror
python D:/.000_AI/ComfyUI-Art/scripts/checkpoint_library.py query --status active
python D:/.000_AI/Models/refresh_model_index.py

# Portfolio audit (when on harness machine)
cd e:/.10_AI-project-management-harness/ai-project-management-harness
python scripts/validate_asset_heavy_audit.py
```
