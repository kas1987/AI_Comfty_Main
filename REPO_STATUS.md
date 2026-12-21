# Repo Status — AI Asset Store

| Field | Value |
|-------|-------|
| **Status** | `ACTIVE` / **PUBLISHED** |
| **Registry ID** | `REPO-AI-ASSETS` |
| **Role** | Canonical ComfyUI-Art runtime, shared Models, GameArt library (not a git product repo) |
| **Local path** | `d:/.000_CUI` |
| **Updated** | 2026-11-22 |
| **Git** | Local `main` tracks `origin/chore/governance-baseline` (GitHub's default HEAD). `origin/main` also exists and now matches local HEAD. A separate `origin/Main` branch holds an unrelated 2-commit upload lineage. See [`docs/GIT.md`](docs/GIT.md), ADR [`docs/adr/0001-fresh-git-baseline.md`](docs/adr/0001-fresh-git-baseline.md) |
| **Remote** | `https://github.com/kas1987/AI_Comfty_Main.git` |

## Rules

1. Git tracks governance and scripts only — no model weight commits (`docs/GIT.md` + `.githooks/pre-commit`).
2. **Active Art:** `Start_ComfyUI_Art.bat` / `ComfyUI-Art` — live outputs under `D:\.121_Studio_Media\.01_StudioShoot`. The `.20_Matrix_Seeds/` tree is **partly retired**: `_OUT/` PNGs were wiped 2026-10-28 and `MATRIX_SEEDS_OUT` in `db_paths.py` already points at `.01_StudioShoot`; `keepers/` is gone and nothing recreates it. But `.20_Matrix_Seeds/char_lora_datasets/` is *still* the configured char-LoRA export root (`export_char_lora_candidates.py:44`) and is recreated by `mkdir(parents=True)` on the next export. `archive/.01_OUT/` is history only.
3. Checkpoint roles/scores: `ComfyUI-Art/library/` + `Models/PIPELINE_CHECKPOINTS.json`.
4. Metadata-lab / pipeline (`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\`, `.01_Taxonomy\`, `.75_Manual_Analysis\`, `.74_Voice_Vault\`, `.72_Lab_Scripts\`): split out of `D:\.000_CUI` (`D:\.000_AI`) on 2026-12-01 ([`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)) — never copy into runtime-hub or harness git repos.
5. March Models quarantine/allowlist meta: **moved off-tree** 2026-11-22 → `D:\_QUARANTINE_2026-11-22_tier1\models-docs\` (`MODEL_RATIONALIZATION_BASELINE_2026-03-23.md`, `MODEL_CATALOG.json`, `ARCHIVE_REVIEW_2026-10.md`). The old `Models` meta subfolder no longer exists. Not active policy.
6. **Root files only:** hub docs (`COMFYUI_HUB.md`, `AGENTS.md`, …), `models.db`, `backup_db.ps1`, workspace JSON. No `_tmp_*.py` (see `archive/root_scratch_2026-11-22/`; audit in [`docs/ARCHIVE_PROVENANCE.md`](docs/ARCHIVE_PROVENANCE.md)).

## Current generation stack (2026-12-20)

| Role | Host | Where | Weights / GB |
|---|---|---|---|
| Primary image host | **Krea-2** — NSFW, as FP8 / GGUF / INT8 / NVFP4 | `Models\diffusion_models\Krea-2\` | 13 / 146.58 |
| Secondary image host | **MOSS-Image** — FP8 / INT8 ConvRot | `Models\diffusion_models\MOSS\` | 9 / 45.07 |
| LoRAs | `Krea2\` (`.01_NSFW`, `archetype`, `characters`, `control`, `style`) and `MOSS\` | `Models\loras\` | 169 / 38.23 Krea-2; 24 / 5.24 MOSS |
| Audio / Music | minimax-music3 | `Models\diffusion_models\minimax-music3\` (+ its text encoder and `dav` VAE) | 3 / 11.10 * |
| Voice / TTS | MOSS-TTS, Qwen-TTS, Kokoro, RVC, Seed-VC | `TTS\`, `Models\moss-tts\`, `Models\qwen-tts\` | — |

Image-host and LoRA counts match [`MODEL_HOSTS.md`](MODEL_HOSTS.md) (measured 2026-12-19; MOSS control pull remeasured 2026-12-20) — treat that file as the canonical routing table rather than duplicating per-file details here. Music row measured 2026-12-09.

\* Music weights are on disk (dit, text encoder, `dav` VAE) but **no workflow JSON in the repo mentions
`minimax`** (audited 2026-12-09, [`docs/MODELS_STALE_AUDIT_2026-12-09.md`](docs/MODELS_STALE_AUDIT_2026-12-09.md)).
Treat the lane as staged until a graph exists.

**Retired:** the entire SDXL / Pony / CyberRealistic family — 244 files, 39.03 GB, purged 2026-11-22
after a verified quarantine round-trip. Wan i2v/t2v retired 2026-10-28. Nothing in the repo runs
SDXL any more; treat any workflow citing it as documentation, not a runnable graph.

**Prompt settings that carry over** (`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\agents\research\2026-11-22-photoreal-nsfw-checkpoints.md`):
turbo with `er_sde` or euler + `simple`, 8–10 steps, 2–2.5 MP; SNOFS and Realism Engine around
0.4–0.6; prompt "photo of", not "photorealism".

## Verification

```bash
# Knowledge plane (doc/JSON/link/host-citation gates; also runs in CI)
python D:/.000_CUI/scripts/check_knowledge.py

# Art library + Models mirror
python D:/.000_CUI/ComfyUI-Art/scripts/checkpoint_library.py query --status active
python D:/.000_CUI/Models/refresh_model_index.py

# Portfolio audit (when on harness machine)
cd e:/.10_AI-project-management-harness/ai-project-management-harness
python scripts/validate_asset_heavy_audit.py
```
