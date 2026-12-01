# Model Hosts — the tracked Krea-2 routing table

**This file is the one *versioned* statement of which checkpoint hosts the pipeline runs, and in
which quantisation.** It exists because the deeper owner, `Models/CHECKPOINT_MASTER.md`, lives in a
git-ignored tree (`Models/` is in `.gitignore`): when the SDXL→Krea-2 switch happened, the owner file
changed but nothing in git did, and `AGENTS.md` kept routing new sessions at the purged `ponyRealism_V23`
— a checkpoint gone for weeks (see `TECH_ASSETS.md` §10, items 1–4). A host table that is not in git
cannot be reviewed.

Measured **2026-11-22**. Re-measure with the commands at the bottom; do not edit the numbers by hand.

## Ownership — what answers which question

| Question | Owner | In git? |
|---|---|---|
| Which hosts are live, at what quantisation | **this file** | yes |
| Per-lane roles, scores, findings | `ComfyUI-Art/library/checkpoints.json` + `loras.json` | no (git-ignored) |
| Per-file disk truth (size, hash, sidecar) | `Models/MODEL_INDEX.json` (run `refresh_model_index.py`) | no |
| Lane roster and deep policy | `Models/CHECKPOINT_MASTER.md`, `Models/WORKING_MODEL.md` | no |
| LoRA shelf playbooks | `Models/loras/Krea2/PLAYBOOK.md`, `Models/loras/Krea2/GONZALES_PLAYBOOK.md` | no (git-ignored) |
| MOSS & VLM companion notes | `Models\moss\MOSS_PLAYBOOK.md`, `Models/vision_language/VLM_STACK.md` | no (git-ignored) |
| Generated Art mirror — never edit | `Models/PIPELINE_CHECKPOINTS.json` | no |
| NSFW host selection and evidence | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\FINDINGS_INDEX.md` → cookbooks | no (split repo) |
| Prompt settings that carry across hosts | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\agents\research\2026-11-22-photoreal-nsfw-checkpoints.md` | no (split repo) |

Rule: **if a doc needs a host path, it cites this file.** Do not restate the inventory in
`AGENTS.md`, `CLAUDE.md`, or `REPO_STATUS.md` — they carry one-line summaries and a pointer.

## Image hosts

| Role | Host | Root | Quants on disk | Weights | GB |
|---|---|---|---|---:|---:|
| **Primary (NSFW + photoreal)** | **Krea-2** | `Models\diffusion_models\Krea-2\` | GGUF, INT4, NVFP4 | 17 | 127.38 |
| Secondary realism | Z-Image Turbo | `Models\diffusion_models\Z-Image\` | INT8 | 1 | 5.78 |
| Angle / pose | Flux2-Klein 9B + 4B | `Models\diffusion_models\Flux2-Klein\` | Q5_K_M, FP8 | 2 | 10.33 |

`Models\diffusion_models\Qwen-Image\` exists but holds **zero** weights — it is a placeholder for a
stack whose VAE is already staged (`Models\vae\qwen_image_vae.safetensors`). Do not route to it.

## Krea-2 — all 17 weights

ComfyUI widget paths are relative to `Models\diffusion_models\`, **single backslash** (a doubled
separator is an HTTP 400, not a style question):

```text
Krea-2\NSFW\GGUF\krea2Sickrealism_v40.gguf
```

| GB | Path under `Models\diffusion_models\` |
|---:|---|
| 6.72 | `Krea-2\NSFW\GGUF\Krea2_turbo_uncensored_edit_v1.1-Q4_K_M.gguf` |
| 8.08 | `Krea-2\NSFW\GGUF\krea2EditSNOFSMerge_v15-Q4_K_M.gguf` |
| 7.74 | `Krea-2\NSFW\GGUF\krea2Sickrealism_v40.gguf` |
| 7.74 | `Krea-2\NSFW\GGUF\lustifyNSFWCheckpoint_v10Krea2_3002352.gguf` |
| 7.75 | `Krea-2\NSFW\GGUF\Lusty_Krea-2_NSFW-Q4_K_M.gguf` |
| 7.75 | `Krea-2\NSFW\GGUF\museByStableYogi_v40Q4Extended.gguf` |
| 8.00 | `Krea-2\NSFW\INT\kreaNoctUncensoredRealism_v60_int4.safetensors` |
| 7.02 | `Krea-2\NSFW\INT\Moody-Krea-Mix-v8_00001__clean-int4_convrot.safetensors` |
| 6.91 | `Krea-2\NSFW\INT\museByStableYogi_v40INT4Extended.safetensors` |
| 7.75 | `Krea-2\NSFW\NVFP\FinePorn_V6.1_NVFP4.safetensors` |
| 7.15 | `Krea-2\NSFW\NVFP\finepornV5TurboNSFW_v5NVFP4.safetensors` |
| 7.15 | `Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors` |
| 8.85 | `Krea-2\NSFW\NVFP\krea2Finalcut_comfyQuantV3_3203340.safetensors` |
| 7.15 | `Krea-2\NSFW\NVFP\museByStableYogi_v40NVFP4Extended.safetensors` |
| 6.76 | `Krea-2\Official\GGUF\krea2_turbo_edit-Q4_K_M.gguf` |
| 7.74 | `Krea-2\Official\GGUF\krea2_turbo-Q4_0.gguf` |
| 7.15 | `Krea-2\Official\NVFP\krea2_turbo_nvfp4.safetensors` |

The same host appears at several quantisations because VRAM headroom, not preference, picks between
them. `NSFW\` and `Official\` are licence/behaviour splits of the *same* base, not different models.

## LoRA shelf — 155 weights, 36.86 GB, all Krea-2

| Shelf | Root | Weights | GB |
|---|---|---:|---:|
| `.01_NSFW` | `Models\loras\Krea2\.01_NSFW\` | 44 | 8.55 |
| `archetype` | `Models\loras\Krea2\archetype\` | 1 | 0.21 |
| `characters` | `Models\loras\Krea2\characters\` | 84 | 17.88 |
| `style` | `Models\loras\Krea2\style\` | 26 | 10.22 |

`characters\` holds the 84-weight figure quoted in `COMFYUI_HUB.md`; 155 / 36.86 GB is the whole
shelf. LoRA discovery is dynamic (LoRA Manager) — a LoRA missing from a saved workflow is **not**
evidence it is unused.

## Auxiliary weights (not image hosts)

| Purpose | Root | Weights | GB |
|---|---|---:|---:|
| Text encoders (Qwen3 / Qwen3-VL / Gemma4 / T5Gemma) | `Models\text_encoders\` | 9 | 58.72 |
| VAEs (Flux2, Qwen-Image, MiniMax music, SD `ae`) | `Models\vae\` | 4 | 1.06 |
| Audio host — MiniMax music3 | `Models\diffusion_models\minimax-music3\` | 1 | 2.33 |
| Legacy audio (only weight left on the `checkpoints` shelf) | `Models\checkpoints\stableaudio3\stable_audio_3_medium.safetensors` | 1 | 8.59 |

## Hugging Face hub cache — not a second host root

`D:\.000_AI\HuggingFace\` is **`HF_HOME`** only (auth + small tooling pulls). **Do not** cache full
image hosts here when they already live under `Models\`.

| Banned in hub cache | Why |
|---|---|
| **`krea/Krea-2-Raw`** (`models--krea--Krea-2-Raw`) | ~58 GB duplicate of the Krea-2 lane already in `Models\diffusion_models\Krea-2\` (17 quantised weights). Removed 2026-11-30. |

Policy: [`docs/HF_CACHE.md`](docs/HF_CACHE.md). Gate: `python scripts/check_knowledge.py` (disk + script scan).

## Retired — never route to these

| Family | Ended | Evidence |
|---|---|---|
| SDXL / Pony / CyberRealistic (PR23, CRP, BSY XL, BSY Pony) — 244 files, 39.03 GB | purged 2026-11-22 | `archive/retired_2026-11-22/MANIFEST.csv` |
| Wan i2v / t2v | retired 2026-10-28 | `Models/VIDEO.md` |
| `checkpoints\Pony`, `checkpoints\SDXL` shelves — 3 weights, 19.38 GB | purged 2026-11-22 | `Models/CHECKPOINT_MASTER.md` |

Wan batch/monitor scripts archived 2026-11-30 under `archive/retired_2026-11-28_pre-krea2/wan-motion-batch/`
(see `D:\.102_Chromatic_Tele\docs\retired\2026-11-30_oneoff-scouts-and-wan.md`).

## Settings that carry across hosts

From the 2026-11-22 research pass: turbo with `er_sde`, or euler with `simple`; 8–10 steps; 2–2.5 MP;
SNOFS (adherence) and Realism Engine (texture) around 0.4–0.6; prompt **"photo of"**, not
"photorealism". Krea-2 beats Z-Image on adherence and looks less painted without LoRAs; Z-Image is
warmer and pickier. Flux2-Klein is the angle/pose model, not the photo pick.

## Re-measure

```powershell
# per-host weight count and size
Get-ChildItem Models\diffusion_models\Krea-2 -Recurse -File |
  Where-Object { $_.Extension -in '.safetensors','.gguf' } |
  Measure-Object Length -Sum | Select-Object Count,@{n='GB';e={[math]::Round($_.Sum/1GB,2)}}

# authoritative per-file index (hashes + sidecars)
python Models/refresh_model_index.py
```

`python scripts/check_knowledge.py` verifies that every `Models\...` path cited by a tracked doc is
declared in this file, so a stale host reference fails CI instead of misleading a session.

