# Folder hub audit — entire `D:\.000_AI`

**Measured:** 2026-11-30 (post-purge). **~415 GB** on disk excluding `.git`.  
**Companions:** [`HF_CACHE.md`](HF_CACHE.md), [`WEEKLY_MAINTENANCE.md`](WEEKLY_MAINTENANCE.md), [`TECH_ASSETS.md`](../TECH_ASSETS.md), [`D_DRIVE_CLEANUP_BACKLOG.md`](D_DRIVE_CLEANUP_BACKLOG.md).

Run `pwsh scripts/measure_hub_folders.ps1` to refresh the size column, or let the weekly task run the full bundle (see `WEEKLY_MAINTENANCE.md`).

---

## Complete top-level inventory

| Name | GB | Verdict | Purge / guard |
|------|---:|---------|----------------|
| **Models/** | ~326 | **Live** — Comfy weight SoT (`MODEL_HOSTS.md`). | No blind deletes. `_archive/` purged 2026-11-30 (manifest in `docs/retired/`). |
| **LMStudio/** | ~38 | Cache **view** of `Models/` GGUFs + ~7 GB `HauhauCS`. | Do not delete `local/` if hardlinked. Relocate via cleanup backlog. |
| **ComfyUI-Art/** | ~17 | **Live** `:8188` (git-ignored nested repo). | Clear `input/` when stopped; run `prune_hub_caches`; never HF-cache full hosts. |
| **tools/** | ~15 | **Live** — `kohya_ss`, `ai-toolkit`, `lora-dataset-studio`. | Dev studio removed. Venvs sacred — only `prune_hub_caches` for junk. |
| **HuggingFace/** | ~7.4 | Hub cache + `token`. | [`HF_CACHE.md`](HF_CACHE.md) — ban `krea/Krea-2-Raw`. |
| **Ollama/** | ~6 | Live `OLLAMA_MODELS`; local Qwen for scorers. | Do not wipe. |
| **TTS/** | ~4.9 | Live audio stack. | Keep `.venv`. |
| **voice-vault/** | ~0.8 | Live package + stages. | Keep; `web/node_modules` gitignored. |
| **.01_Taxonomy/** | ~0.7 | Live JSON + `_internal` images (gitignored rasters). | Mirror in pipeline is hardlink — do not “dedupe delete”. |
| **archive/** | ~0.08 | Retired bytes (`docs/retired/` index). Git-ignored. | No `node_modules` in archive; keep wave folders. |
| **backups/** | ~0.05 | Local DB snapshots. Git-ignored. | `prune_backups.ps1` (2 dated + `lora-manager-ui`). |
| **.75_Manual_Analysis/** | ~0.03 | Frozen cookbooks. | Keep. |
| **.80_DBs/** | ~0.03 | Hub DBs + `.80_DBs/pipeline/`. Git-ignored. | Probe PNGs in `audit_telemetry/` — OK to prune. |
| **.cursor/** | ~0.03 | Rules + skills (mostly tracked). | Keep. |
| **models.db** | ~0.02 | Live registry at repo root. | `backup_db.ps1` only. |
| **.agents/** | ~0.02 | Skills tracked; `state/` gitignored (~10 MB). | Optional clear `state/` if agents misbehave. |
| **.70_NSFW_Pipeline/** | ~0.01 | Live pipeline code + harness. | Git plane. |
| **scripts/** | ~0.01 | Repo utilities. | Git plane. |
| **ci/** | ~0 | Pytest quarantine lists. | Keep. |
| **docs/** | ~0 | Governance (in git). | Keep. |
| **logs/** | 0 | Reserved runtime logs. Git-ignored. | Empty is fine. |
| **.00_Starter_BATs/** | ~0 | Launchers (in git). | Dev starters stubbed retired. |
| **.githooks/**, **.github/** | ~0 | Hooks + Actions. | Keep. |
| **.claude/**, **.cline/**, **.codex/** | ~0 | Local/editor; mostly gitignored. | Keep pointers in git only. |
| **.vscode/** | ~0 | Local settings (partial ignore). | Keep. |
| **.pytest_cache/** | 0 | Should be absent after prune. | `prune_hub_caches.ps1` |
| **ComfyUI-Art-Dev/** | — | **Retired 2026-11-30** | [`2026-11-30_comfyui-art-dev.md`](retired/2026-11-30_comfyui-art-dev.md) |
| **.20_Matrix_Seeds/**, **.90_Pipeline/**, **09_REGISTRY/** | — | **Absent** (retired or on-demand). | Do not recreate without doc. |

### Root governance files (in git)

`AGENTS.md`, `COMFYUI_HUB.md`, `MODEL_HOSTS.md`, `PROJECT_INDEX.json`, `REPO_STATUS.md`, `TECH_ASSETS.md`, `CLAUDE.md`, hub ADRs under `docs/`.

### Never in git

`Models/`, caches (`HuggingFace/`, `LMStudio/`, `Ollama/`), `ComfyUI-Art/`, `tools/` trees, `backups/`, `.80_DBs/`, weight extensions — see `.gitignore` + pre-commit hook.

---

## Models/ shelf map (live only — do not purge without lane review)

| Shelf | GB (approx) |
|-------|------------:|
| `diffusion_models/` | 131 |
| `loras/` | 46 |
| `text_encoders/` | 37 |
| `vision_language/` | 31 |
| `moss-tts/`, `qwen-tts/` | 33 |
| `checkpoints/` (legacy audio) | 9 |
| `seed-vc/`, `audio8/`, `face_analysis/` | 16 |
| Other aux | smaller |

---

## Maintenance (whole hub)

```powershell
pwsh scripts/measure_hub_folders.ps1
pwsh scripts/prune_hub_caches.ps1      # __pycache__, .pytest_cache, HF xet logs, probe PNGs, backups
python scripts/check_knowledge.py      # routing + HF ban
hf cache scan
```

**Banned patterns (all caches):** full image hosts already under `Models/diffusion_models/` — especially `krea/Krea-2-Raw` in HuggingFace.

---

## Executed 2026-11-30 (session)

| Action | ~Freed |
|--------|-------:|
| HF `krea/Krea-2-Raw` | 58 GB |
| `Models/_archive/` | 50 GB |
| `ComfyUI-Art-Dev/` | 5.9 GB |
| `tools/lora-dataset-studio-dev/` | 0.37 GB |
| `archive` `node_modules` | 0.76 GB |
| `backups/` prune | 0.18 GB |
| `ComfyUI-Art/input/` | 0.34 GB |
| `file_metadata.csv` + root scan script | 0.11 GB |
| `prune_hub_caches` (pycache/pytest/etc.) | ~0.7 GB |
| `.venv-prompt-scoring`, audit PNGs, HF xet logs | small |

**Total session reclaim (order of magnitude):** **~116 GB** plus regenerable cache bytes.