# Model Hosts — the tracked Krea-2 routing table

**This file is the one *versioned* statement of which checkpoint hosts the pipeline runs, and in
which quantisation.** It exists because the deeper owner, `Models/CHECKPOINT_MASTER.md`, lives in a
git-ignored tree (`Models/` is in `.gitignore`): when the SDXL→Krea-2 switch happened, the owner file
changed but nothing in git did, and `AGENTS.md` kept routing new sessions at the purged `ponyRealism_V23`
— a checkpoint gone for weeks (see `TECH_ASSETS.md` §10, items 1–4). A host table that is not in git
cannot be reviewed.

Measured **2026-12-09**. Re-measure with the commands at the bottom; do not edit the numbers by hand.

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
`AGENTS.md` or `REPO_STATUS.md` — they carry one-line summaries and a pointer.

## Image hosts

| Role | Host | Root | Quants on disk | Weights | GB |
|---|---|---|---|---:|---:|
| **Primary (NSFW + photoreal)** | **Krea-2** | `Models\diffusion_models\Krea-2\` | FP8, GGUF, INT8, NVFP4 | 7 | 71.62 |
| MOSS image | MOSS Image SFT | `Models\diffusion_models\moss_image_sft_int8_convrot.safetensors` | INT8 | 1 | 5.04 |

## Krea-2 — all 7 weights

ComfyUI widget paths are relative to `Models\diffusion_models\`, **single backslash** (a doubled
separator is an HTTP 400, not a style question):

```text
Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors
```

Each `Krea-2\NSFW\{FP8,NVFP,GGUF,INT}\` lane keeps **`.safetensors` / `.gguf` at the lane root** for
Comfy `UNETLoader` paths. Sidecars live under `Meta\` (LoRA-Manager JSON), `Docs\<stem>\` (README,
hub/civitai JSON, sample images), and `Logs\` (download traces). `NVFP\Meta\` mirrors FP8 metadata
for shelf tools.

| GB | Path under `Models\diffusion_models\` |
|---:|---|
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors` |
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\Krea2-SAT-DirtyUncut-fp8.safetensors` |
| 11.94 | `Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors` |
| 7.74 | `Krea-2\NSFW\GGUF\lustifyNSFWCheckpoint_v10Krea2_3002352.gguf` |
| 12.57 | `Krea-2\NSFW\INT\CyberRealistic_Krea2_V4.0_int8_convrot.safetensors` |
| 7.75 | `Krea-2\NSFW\NVFP\FinePorn_V7_NVFP4.safetensors` |
| 7.15 | `Krea-2\NSFW\NVFP\krea2EditSNOFSMerge_v15-nvfp4.safetensors` |

The same host appears at several quantisations because VRAM headroom, not preference, picks between
them.

## LoRA shelf — 171 weights, 38.79 GB (Krea-2 + MOSS)

| Shelf | Root | Weights | GB |
|---|---|---:|---:|
| Krea-2 `.01_NSFW` | `Models\loras\Krea2\.01_NSFW\` | 58 | 10.27 |
| Krea-2 `archetype` | `Models\loras\Krea2\archetype\` | 1 | 0.21 |
| Krea-2 `characters` | `Models\loras\Krea2\characters\` | 85 | 17.89 |
| Krea-2 `control` | `Models\loras\Krea2\control\` | 2 | 1.02 |
| Krea-2 `style` | `Models\loras\Krea2\style\` | 23 | 8.83 |
| MOSS | `Models\loras\MOSS\` | 2 | 0.57 |

`Krea2\characters\` holds 85 weights (17.89 GB); `Krea2\` totals 169 weights (38.23 GB), and the
whole LoRA shelf is 171 weights (38.79 GB). LoRA discovery is dynamic (LoRA Manager) — a LoRA missing
from a saved workflow is **not** evidence it is unused.

## Auxiliary weights (not image hosts)

| Purpose | Root | Weights | GB |
|---|---|---:|---:|
| Text encoders (Gemma4 / MiniMax / Qwen3.5 / Qwen3-VL / T5Gemma) | `Models\text_encoders\` | 5 | 29.84 |
| VAEs (MiniMax music, SD `ae`) | `Models\vae\` | 2 | 0.51 |
| Audio host — MiniMax music3 | `Models\diffusion_models\minimax-music3\` | 1 | 2.33 |
| Legacy audio (only weight left on the `checkpoints` shelf) | `Models\checkpoints\stableaudio3\stable_audio_3_medium.safetensors` | 1 | 8.59 |

## Hugging Face hub cache — not a second host root

`D:\.000_CUI\HuggingFace\` is **`HF_HOME`** only (auth + small tooling pulls). **Do not** cache full
image hosts here when they already live under `Models\`.

| Banned in hub cache | Why |
|---|---|
| **`krea/Krea-2-Raw`** (`models--krea--Krea-2-Raw`) | ~58 GB duplicate of the Krea-2 lane already in `Models\diffusion_models\Krea-2\` (17 quantised weights). Removed 2026-11-30. |

Policy: [`docs/HF_CACHE.md`](docs/HF_CACHE.md). Gate: `python scripts/check_knowledge.py` (disk + script scan).

## Retired — never route to these

| Family | Ended | Evidence |
|---|---|---|
| SDXL / Pony / CyberRealistic (PR23, CRP, BSY XL, BSY Pony) — 244 files, 39.03 GB | purged 2026-11-22 | `archive/retired_2026-11-22/MANIFEST.csv` |
| Flux2-Klein, Z-Image, Qwen-Image | retired 2026-12-09 | `Models\_archive\2026-12-09_orphan_vaes\` |
| Wan i2v / t2v | retired 2026-10-28 | `Models/VIDEO.md` |
| `checkpoints\Pony`, `checkpoints\SDXL` shelves — 3 weights, 19.38 GB | purged 2026-11-22 | `Models/CHECKPOINT_MASTER.md` |

Wan batch/monitor scripts archived 2026-11-30 under `archive/retired_2026-11-28_pre-krea2/wan-motion-batch/`
(see `D:\.102_Chromatic_Tele\docs\retired\2026-11-30_oneoff-scouts-and-wan.md`).

## Settings that carry across hosts

From the 2026-11-22 research pass: turbo with `er_sde`, or euler with `simple`; 8–10 steps; 2–2.5 MP;
SNOFS (adherence) and Realism Engine (texture) around 0.4–0.6; prompt **"photo of"**, not
"photorealism".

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

