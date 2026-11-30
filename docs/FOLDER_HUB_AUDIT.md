# Folder hub audit — top-level runtime trees

**Measured:** 2026-11-30 (recursive file sizes).  
**Companion:** [`HF_CACHE.md`](HF_CACHE.md) (hub-cache sub-policy).  
**Prior inventory:** [`TECH_ASSETS.md`](../TECH_ASSETS.md) (2026-11-22 — numbers below supersede where different).

| Folder | GB | Files | Verdict | Purge / guard |
|--------|---:|------:|---------|----------------|
| `archive/` | 0.85→**~0.09** | 24k→**~3k** | **Retired bytes** — indexed in [`docs/retired/`](retired/) + [`CURRENT_STACK.md`](CURRENT_STACK.md). Git-ignored. | Drop **`node_modules/`** inside archive only (~0.76 GB in `ComfyNodeDesigner/`). **Never** delete wave folders without updating `docs/retired/*`. |
| `backups/` | 0.23→**~0.05** | 103→**~20** | **Live** — `backup_db.ps1` session snapshots. | Keep **2 newest** dated folders + `lora-manager-ui/`. Prune older with [`scripts/prune_backups.ps1`](../scripts/prune_backups.ps1). |
| `ci/` | ~0 | 8 | **Live** — pytest quarantine path lists (`ci/quarantine/`). | No purge. |
| `ComfyUI-Art/` | 17.7 | 117k | **Live** — production Comfy `:8188`. Parent git-ignored. | No tree delete. Optional: clear `input/` uploads. Do not duplicate hosts into `HuggingFace/`. |
| `ComfyUI-Art-Dev/` | — | — | **Retired 2026-11-30** — worktree removed (~5.9 GB). | [`docs/retired/2026-11-30_comfyui-art-dev.md`](retired/2026-11-30_comfyui-art-dev.md); `scripts/teardown_comfy_art_dev.ps1` |
| `docs/` | ~0 | 26 | **Live** — governance plane (in git). | No purge. |
| `HuggingFace/` | 7.4 | 224 | **Hub cache** — not production weights. | [`HF_CACHE.md`](HF_CACHE.md) — **banned:** `krea/Krea-2-Raw`. Keep `token`. |
| `LMStudio/` | 37.9 | 12 | **Mostly views of `Models/`** — `local/` GGUFs hardlink to `Models/vision_language/` + `Models/llm/`. ~7 GB unique in `HauhauCS/`. | **Do not delete `local/`** — frees nothing if hardlinked. Relocate per [`D_DRIVE_CLEANUP_BACKLOG.md`](D_DRIVE_CLEANUP_BACKLOG.md) slice 3. |
| `logs/` | 0 | 0 | **Reserved** — git-ignored runtime logs. | Empty is healthy. |
| `Models/` | ~325 | 210k | **Live SoT** for ComfyUI weights. | `_archive/` **purged 2026-11-30** (~50 GB superseded encoders/LoRAs) — manifest in `docs/retired/`. Pony/SDXL purged 2026-11-22. |
| `Ollama/` | 6.0 | 50 | **Live `OLLAMA_MODELS` root** — local `eriktonon/qwen3.8-uncensored:9b` (~6.4 GB) for pipeline ollama scorers. | Do not wipe; cloud-only tags in `ollama list` use no disk here. |
| `scripts/` | ~0.01 | 100 | **Live** — repo utilities (in git). | No purge. |
| `tools/` | 15.4 | 182k | **Live trainers** — `kohya_ss` 9.2 GB, `ai-toolkit` 4.2 GB, dataset studios 2 GB; ~all `.venv`. | Do not delete venvs without reinstall plan. |
| `TTS/` | 4.9 | 30k | **Live** — TTS stack; `.venv` is bulk. | Keep. |
| `voice-vault/` | 0.78 | 21k | **Live** — nested package + stages. | Keep split per cleanup backlog. |

**Total (these 15 folders):** ~475 GB logical (dominated by `Models/`).

---

## Per-folder notes

### `archive/`

- **`retired_2026-11-28_pre-krea2/`** — pre–Krea-2 pipeline waves; tracked indexes in `docs/retired/2026-11-30_*`.
- **`root-tools-orphans/`** — retired ComfyNodeDesigner + dataset studio bats; **0.76 GB was `node_modules/`** (regenerable `npm ci`).
- **`retired_2026-11-30_matrix-seeding-hub/`**, **`retired_2026-11-28_matrix-reviewer/`** — marker/small trees.

### `ComfyUI-Art/` (large children)

| Child | GB | Note |
|-------|---:|------|
| `custom_nodes/` | 10.6 | LatentSyncWrapper 6.6, controlnet_aux 3.4 — live plugins |
| `.venv` | 6.0 | Torch stack — reinstallable |
| `input/` | 0.34 | Stale uploads — safe to clear when Art is stopped |

### `backups/` retention

```
Keep: 2 newest yyyy-MM-dd_HH-mm + lora-manager-ui/
Run:  pwsh scripts/prune_backups.ps1
```

### `Models/` — not in scope for blind purge

Audit weights with `python Models/refresh_model_index.py` and lane policy in `Models/CHECKPOINT_MASTER.md`.  
`_archive/` holds quarantined encoders/LoRAs — delete only after manifest review.

### Duplicate-host rule (all caches)

| Cache | Banned pattern |
|-------|----------------|
| `HuggingFace/` | Full `krea/Krea-2-Raw` diffusers tree |
| `HuggingFace/` | Any **production image host** already under `Models/diffusion_models/` |
| Hub pulls generally | Use `Models\` + `MODEL_HOSTS.md` for intentional staging |

---

## Executed 2026-11-30

| Action | ~Freed |
|--------|-------:|
| HF: remove `models--krea--Krea-2-Raw` | 58 GB |
| `backups/`: prune to 2 dated + `lora-manager-ui` | 0.18 GB |
| `archive/.../ComfyNodeDesigner/node_modules` | 0.76 GB |
| `ComfyUI-Art/input/` cleared | 0.34 GB |
| `ComfyUI-Art-Dev/` worktree teardown | 5.9 GB |
| `tools/lora-dataset-studio-dev/` | 0.37 GB |
| `Models/_archive/` (superseded encoders + retired LoRAs) | ~50 GB |

---

## Maintenance commands

```powershell
# Sizes (this audit)
Get-ChildItem D:\.000_AI\<folder> -Recurse -File -EA SilentlyContinue |
  Measure-Object Length -Sum

python scripts/check_knowledge.py   # HF ban + routing
pwsh scripts/prune_backups.ps1
hf cache scan
```