# D:\.000_CUI — ComfyUI & Model Runtime Hub

Central AI asset store and inference runtime hub (`ComfyUI-Art`, `Models`, `LMStudio`, `Ollama`, `TTS`, `HuggingFace`, `tools`; compat junction `D:\.000_AI`). Metadata-lab / prompt-analysis / Voice Vault / taxonomy surfaces split on 2026-12-01 to `D:\.102_Chromatic_Tele` — see [`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md).

## Directory Map

Verified 2026-12-01 against the post-split runtime hub tree. Moved lab trees (`.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `.01_Taxonomy/`, `voice-vault/`) are untracked and gitignored here pending W7 cleanup; `miga.db`, `run_index.db`, `seed_library.db`, and `gen_intelligence.db` are retired.

| Directory | Purpose |
|---|---|
| `Models/` | Shared weight library, `is_default: true` in `extra_model_paths.yaml`. Hosts are `diffusion_models/` (Krea-2, Flux2-Klein, Z-Image) and `loras/Krea2/` |
| `ComfyUI-Art/` | **Canonical runtime** — live outputs, `user/default/workflows/`, and `library/` findings (checkpoints.json, loras.json) |
| `ComfyUI-Art-Dev/` | **Retired 2026-11-30** — see `docs/retired/2026-11-30_comfyui-art-dev.md` |
| `.80_DBs/` | Runtime telemetry DBs only (`audit_telemetry/`). Lab DBs (`pipeline/`, `voice_vault.db`, `models.db` mirror) moved to `D:\.102_Chromatic_Tele\.80_DBs\` |
| `scripts/` | Runtime-hub utility & gate scripts (`audit_models.py`, `check_paths.py`, `check_knowledge.py`, `check_hygiene.py`, `check_pytest.py`, weekly cache maintenance) |
| `TTS/` | TTS assets, voices, venv (stays in runtime hub; `voice-vault` moved to `D:\.102_Chromatic_Tele\.74_Voice_Vault`) |
| `.00_Starter_BATs/` | Start/stop launchers for each runtime |
| `09_REGISTRY/` | Asset-ingestion registry write root for `scripts/asset_*.py`. **Currently empty** — it expects `asset-root-contract.yaml`, which does not exist yet (open item; the scripts `mkdir` this folder then fail on the missing contract) |
| `archive/` | Git-ignored retirement/provenance home. Holds only `root_scratch_2026-11-22/`; the `retired_2026-11-22/` manifests cited elsewhere were **absent on 2026-11-22** — audit in [`docs/ARCHIVE_PROVENANCE.md`](docs/ARCHIVE_PROVENANCE.md) |
| `backups/` | Dated DB and ComfyUI snapshots |
| `docs/` | Git plane and ADRs |
| `HuggingFace/` | HF hub cache + `token` — policy [`docs/HF_CACHE.md`](docs/HF_CACHE.md) (**never** `krea/Krea-2-Raw`) |
| `LMStudio/`, `Ollama/` | Local inference runtime caches |
| `logs/` | Git-ignored; `weekly_hub_maintenance.log` from [`docs/WEEKLY_MAINTENANCE.md`](docs/WEEKLY_MAINTENANCE.md) |

## Key Paths

| Resource | Path |
|---|---|
| Models DB | `D:\.000_CUI\models.db` — backed up to `D:\.000_CUI\backups\` on session end |
| Checkpoints | `D:\.000_CUI\Models\checkpoints\` |
| LoRAs | `D:\.000_CUI\Models\loras\` |
| Taxonomy DB | `D:\.04_Prism\taxonomy.db` |

## Critical Rules

### Checkpoint routing

`MODEL_HOSTS.md` is the tracked host table (weights, quantisations, counts) and is the versioned
answer; `Models/CHECKPOINT_MASTER.md` remains the deeper lane policy inside the git-ignored tree.

- **Live image host: Krea-2** — `Models\diffusion_models\Krea-2\NSFW\` and
  `Models\diffusion_models\Krea-2\Official\`, as GGUF / INT4 / NVFP4 (17 weights, 127.38 GB).
  LoRAs in `Models\loras\Krea2\` (155 weights, 36.86 GB, split `.01_NSFW` / `archetype` /
  `characters` / `style`).
- **Secondary realism: Z-Image Turbo** (`Models\diffusion_models\Z-Image\`, a single INT8 weight).
  Cross-checked against Krea as the other photo option; the Krea LoRA shelf does not apply to it.
- **Flux2-Klein 9B/4B** is the angle/pose model, not the photo pick.
- `Models\diffusion_models\Qwen-Image\` holds **zero** weights — a placeholder, not a lane.
- **SDXL / Pony / CyberRealistic: purged 2026-11-22.** PR23 (`ponyRealism_V23`), CRP
  (`CyberRealisticPony_V16`), BSY XL and BSY Pony no longer exist. The inventory was
  `archive\retired_2026-11-22\MANIFEST.csv`, but that manifest is absent on disk
  ([`docs/ARCHIVE_PROVENANCE.md`](docs/ARCHIVE_PROVENANCE.md)). Never reference them in a new workflow.
- SDXL is now a *reference* generation only — the 2026-08→10 community threads rank it
  behind Krea 2 and Z-Image for new photoreal work
  (`D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\agents\research\2026-11-22-photoreal-nsfw-checkpoints.md`).

### ComfyUI path format
Use **single backslash** in weight paths: `Krea2\characters\<lora>.safetensors`
Double backslash causes HTTP 400 errors in ComfyUI API.

### Python scripts
- Always `Path(__file__).resolve().parent` — never hardcoded `Path("D:/...")`
- Cross-project paths: use `.anchor` to get drive root then reconstruct

### Versioning
Always `grep VERSION` before setting any version constant — version constants rotate all seeds.

## Known Gotchas

- `validate_gold_seeds.py` is **CRP-only**, and CRP was retired 2026-11-22 — it cannot validate
  anything against the current Krea-2 host
- Overlay JSONs have **no checkpoint field** — routing lives in SKILL.md and findings docs only
- `Colombian + genital vocab` = near-guaranteed sex act contamination; full NEG block required
- `"hood"` near genital context fires as hooded garment; use `VCH piercing, curved barbell piercing` only
- *(historical, kept for the lesson)* PR23 side/rear/doggy poses fired an outdoor prior — the
  NEG-token habit carries over to Krea-2, but PR23 itself is retired

## Key Scripts

Runtime-hub utilities live in `scripts/`. All metadata-lab, NSFW pipeline, and Voice Vault code moved to `D:\.102_Chromatic_Tele` on 2026-12-01 (`.70_NSFW_Pipeline/scripts/`, `.72_Lab_Scripts/`, `.74_Voice_Vault/`).

| Script | Location | Purpose |
|---|---|---|
| `audit_models.py` | `scripts/` | Model audit |
| `check_paths.py` | `scripts/` | Tree drift check |
| `check_knowledge.py` / `check_hygiene.py` | `scripts/` | Knowledge & git hygiene gates |
| `check_pytest.py` | `scripts/` | Hub pytest gate (metadata-lab suites moved to `D:\.102_Chromatic_Tele\scripts\check_pytest.py`) |
| `weekly_hub_maintenance.ps1` | `scripts/` | Weekly cache & knowledge maintenance |
| `run_focus_matrix.py` / `ethnicity_sweep.py` / `act_sweep.py` | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts/` | Metadata-lab matrix & sweep CLIs |
| `sweep_batches.py` | `D:\.102_Chromatic_Tele\.72_Lab_Scripts\` | Sweep batch orchestration |


## Split & Drift Resolution (2026-12-01)

- **Metadata-lab split completed:** `.01_Taxonomy/`, `.70_NSFW_Pipeline/`, `.75_Manual_Analysis/`, `voice-vault/` (-> `.74_Voice_Vault`), lab scripts (-> `.72_Lab_Scripts/`), and lab `.80_DBs/` moved to `D:\.102_Chromatic_Tele` ([`docs/retired/2026-12-01_lab-split.md`](docs/retired/2026-12-01_lab-split.md)).
- **Retired DBs & fork cleanup:** `miga.db`, `run_index.db`, `seed_library.db`, and `gen_intelligence.db` were retired; the root `scripts/` vs `.70_NSFW_Pipeline/scripts/` fork drift is resolved by moving the live lab scripts to `D:\.102_Chromatic_Tele` (`generation_run` now defaults to in-memory tracking).
- **`export_db_snapshot.py` does not exist** anywhere in either tree.
- **Wan scripts archived 2026-11-30** (`wan_enhanced_motion_batch.py`, `wan_output_monitor.py`; Wan weights retired 2026-10-28, `Models/CHECKPOINT_MASTER.md`).


## Knowledge gate (CI)

Tracked docs are validated, not merely trusted:

```bash
python scripts/check_knowledge.py   # JSON/YAML parse, relative links, host citations, retired tokens
python scripts/check_pytest.py      # harness suite, with a known-failure quarantine
```

CI runs both plus a tracked-bytes hygiene check — see [`docs/CI.md`](docs/CI.md). The host-citation
rule is the one that matters: any `Models\...` path in a routing document must be declared in
`MODEL_HOSTS.md`, so a stale checkpoint reference fails the build instead of a session.

## Session Completion

When ending a session that changed tracked files and `origin` exists: run `python scripts/check_knowledge.py` if docs changed, commit, then `git pull --rebase` → `git push`. See [`docs/GIT.md`](docs/GIT.md).
