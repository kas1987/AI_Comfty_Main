# Model Hosts — the tracked Krea-2 and MOSS-Image routing table

**This file is the one *versioned* statement of which checkpoint hosts the pipeline runs, and in
which quantisation.** It exists because the deeper owner, `Models/CHECKPOINT_MASTER.md`, lives in a
git-ignored tree (`Models/` is in `.gitignore`): when the SDXL→Krea-2 switch happened, the owner file
changed but nothing in git did, and `AGENTS.md` kept routing new sessions at the purged `ponyRealism_V23`
— a checkpoint gone for weeks (see `TECH_ASSETS.md` §10, items 1–4). A host table that is not in git
cannot be reviewed.

Measured **2026-12-19**. MOSS control pull remeasured **2026-12-20**. Lane-root recurse remeasured **2026-12-24**. Re-measure with the commands at the bottom; do not edit the numbers by hand.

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
| **Primary (NSFW + photoreal + LoRA stack)** | **Krea-2** | `Models\diffusion_models\Krea-2\` | FP8, GGUF, INT8, NVFP4 | 10 | 114.96 |
| **Secondary (candid realism + fast ideation)** | **MOSS-Image** | `Models\diffusion_models\MOSS\` | FP8, INT8 ConvRot | 9 | 45.07 |

## Krea-2 — all 10 live weights (3 archived 2026-12-23)

ComfyUI widget paths are relative to `Models\diffusion_models\`, **single backslash** (a doubled
separator is an HTTP 400, not a style question):

```text
Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors
```

Each `Krea-2\NSFW\{FP8,NVFP,GGUF,INT}\` lane keeps **`.safetensors` / `.gguf` at the lane root** for
Comfy `UNETLoader` paths. Sidecars live under `Meta\` (LoRA-Manager JSON), `Docs\<stem>\` (README,
hub/civitai JSON, sample images), and `Logs\` (download traces). `NVFP\Meta\` mirrors FP8 metadata
for shelf tools.

| GB | Path under `Models\diffusion_models\` | Selected by a live graph |
|---:|---|---|
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\gonzaLomoKrea2_v50_fp8.safetensors` | yes — 15 graphs (#1 `krea2_xy` quality) |
| 12.84 | `Krea-2\NSFW\FP8 (native 4070)\GonzalomoRedefinedFp8.safetensors` | no (**locked 2026-12-23 RLY flagship/glam FP8** per ADR 0051 eye read; `#1` P3b `0.8117`) |
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\Krea2-SAT-DirtyUncut-fp8.safetensors` | no |
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\Krea2-Ronin-V1-fp8.safetensors` | no |
| 11.94 | `Krea-2\NSFW\FP8 (native 4070)\lustify-v10-krea-turbo-fp8.safetensors` | yes — 21 graphs (**stylized/creative & white-wall reserve** per ADR 0051 eye read) |
| 7.74 | `Krea-2\NSFW\GGUF\lustifyNSFWCheckpoint_v10Krea2_3002352.gguf` | no |
| 12.57 | `Krea-2\NSFW\INT\CyberRealistic_Krea2_V4.0_int8_convrot.safetensors` | no (**locked 2026-12-23 RLY fast daily INT8** per ADR 0051 eye read; ~`25s`, Phoenix peak `0.8358`) |
| 13.16 | `Krea-2\NSFW\INT\finepornV6TurboNSFW_v6INT8.safetensors` | no (added 2026-12-18; 36–39% faster than V7 NVFP4) |
| 12.25 | `Krea-2\NSFW\INT\krea2EditSNOFSMerge_v16-int8_convrot.safetensors` | yes — 5 Edit graphs (retained 2026-12-23) |
| 7.75 | `Krea-2\NSFW\NVFP\FinePorn_V7_NVFP4.safetensors` | no |

**Archived 2026-12-23 (`31.63 GB`, reversible):** `krea2EditSNOFSMerge_v15-nvfp4.safetensors` (`7.15 GB`), `krea2_coloss_turbo_nsfw_fp8_scaled.safetensors` (`12.24 GB`), and `Krea2-Serendipity-V3-fp8.safetensors` (`12.24 GB`) moved to `Models\_archive\2026-12-23_retired_krea2\` (`0` live workflows; undo manifest inside).

**Lane-root disk vs live table (remeasured 2026-12-24):** `Get-ChildItem Models\diffusion_models\Krea-2 -Recurse` reports **13** `.safetensors`/`.gguf` files totaling **152.01 GB**. The live routing table above stays **10** weights / **114.96 GB**. The extra three files are ADR [`0048`](docs/adr/0048-rly-lab-quarantined-challenger-weights-and-conditioning-rebalance.md) quarantined challengers sitting at the same lane roots; they are not live defaults:

| GB | Path under `Models\diffusion_models\` | Role |
|---:|---|---|
| 12.24 | `Krea-2\NSFW\FP8 (native 4070)\krea2_turbo_fp8_scaled.safetensors` | ADR 0048 lab challenger; not a live host |
| 12.57 | `Krea-2\NSFW\INT\krea2_turbo_int8_convrot.safetensors` | ADR 0048 lab challenger; not a live host |
| 12.25 | `Krea-2\NSFW\INT\SICK_OLLIE_Krea2-int8_convrot.safetensors` | ADR 0048 lab challenger; not a live host |

**RLY Lab Eye-Read Role Lock (2026-12-23, 60 RTX 4070 renders, [`docs/adr/0051-empirical-bench-results-and-continuous-evidence-loop.md`](docs/adr/0051-empirical-bench-results-and-continuous-evidence-loop.md)):**
- **Fast daily / iteration (INT8):** `CyberRealistic_Krea2_V4.0_int8_convrot.safetensors` (~`25s`, Phoenix peak `0.8358`, steady `0.8251–0.8317` on `A04_dry`, `P3b` Aspen `0.8158`).
- **Glam / flagship (FP8):** `GonzalomoRedefinedFp8.safetensors` (~`32–45s`, `#1` `P3b` 2-anchor average `0.8117`; watch specular highlights on mirror-chrome/neon).
- **Stylized / creative & clean white-wall reserve (FP8):** `lustify-v10-krea-turbo-fp8.safetensors` (~`39s`, lowest highlight clip on bright/chrome scenes).
- **Recommended RLY lab core recipe:** `832×1216` (`R0`) + core `BetaSamplingScheduler(0.5, 0.7)` + `SplitSigmas(step=3)` (`shift 5.0`, `S2`) + `Realism Engine v3.1 @ 0.6` (`P1–P7` prompt lints: no `wet`/`windblown`/`flyaway`/`teardrop`). Live UI still `RLY_Character_Still.json` defaults to `CyberReal_V4` + `S2` + Realism `0.6`. Swap the UNET to `GonzalomoRedefinedFp8` for the glam preset.

The same host appears at several quantisations because VRAM headroom, not preference, picks between
them. The "no" rows are kept seats, not dead weight: three UNET targets cover every live graph, but a
seat is chosen per run. Do not delete a seat on "no graph selects it" alone — the 2026-12-09 audit
([`docs/MODELS_STALE_AUDIT_2026-12-09.md`](docs/MODELS_STALE_AUDIT_2026-12-09.md)) separates seats
that `Models\CHECKPOINT_MASTER.md` owns from weights nothing anywhere mentions.

## MOSS-Image — 9 weights, 45.07 GB (re-introduced 2026-12-18)

ComfyUI widget paths are relative to `Models\diffusion_models\`, **single backslash**. INT8 ConvRot
weights sit at the `MOSS\INT\` lane root; the FP8 seat sits at `MOSS\FP8 (native 4070)\`. Sidecars
live under `Meta\` and `Docs\<stem>\`, matching the Krea-2 layout. Loader paths include the lane
folder (`MOSS\INT\…` or `MOSS\FP8 (native 4070)\…`).

| GB | Path under `Models\diffusion_models\` | Selected by a live graph |
|---:|---|---|
| 5.04 | `MOSS\INT\Dirty-MossV3-CONVROT8.safetensors` | yes — basic graphs `02`/`03` under `workflows\MOSS\` (raw night-flash candid realism; `25st`, `CFG 2.5`, `er_sde`, `30.1s`; `4.5s` w/ 4-step LoRA) |
| 5.04 | `MOSS\INT\gonzaLomoMoss_v12_dmd_int8_convrot.safetensors` | yes — basic graph `01` under `workflows\MOSS\` (fast DMD ideation; `8st`, `CFG 1.0`, `euler`, `10.6s`) |
| 5.04 | `MOSS\INT\juggernaut_moss_v1_int8_convrot.safetensors` | no (eval-queue seat) |
| 4.74 | `MOSS\INT\Moody-Moss-Mix-V7.2_int8_convrot.safetensors` | no (eval-queue seat) |
| 5.04 | `MOSS\INT\moss_image_sft_int8_convrot.safetensors` | yes — basic graphs `04`/`05` under `workflows\MOSS\` (official Edit r64 and CharRef host) |
| 5.04 | `MOSS\INT\Moss-PaxSinica_V3_int8_convrot.safetensors` | no (eval-queue seat) |
| 5.04 | `MOSS\INT\Ray_Moss_Artshoot_v1Re2_int8convrot.safetensors` | no (eval-queue seat) |
| 5.04 | `MOSS\INT\Realism By Stable Yogi Moss V2.5 Extended INT8-ConvRot C97.safetensors` | no |
| 5.04 | `MOSS\FP8 (native 4070)\Realism By Stable Yogi Moss V2.5 Extended fp8-scaled C97.safetensors` | no |

The "no" rows are kept seats, not dead weight. Live graphs currently select Dirty-MossV3,
gonzaLomoMoss v1.2 DMD, and official SFT INT8; the rest of the shelf is available per run. Eval-queue downloads land in
`MOSS\INT\` (`scripts/download_moss_eval_queue.py`).

Uses `Models\text_encoders\qwen3.5_9b_w4a8_gptq.safetensors` (`CLIPLoader type=moss_image`) for the live T2I/edit/CharRef graphs. The official color/depth template loads `Models\text_encoders\qwen3.5_9b_int8_convrot.safetensors`. VAE is `Models\vae\flux2-vae_small.safetensors`, latent node `EmptyFlux2LatentImage`. Keep MOSS LoRAs under `Models\loras\MOSS\` (separate from `Krea2\`).

## LoRA shelf — 193 weights, 43.47 GB (Krea-2 + MOSS)

| Shelf | Root | Weights | GB |
|---|---|---:|---:|
| Krea-2 `.01_NSFW` | `Models\loras\Krea2\.01_NSFW\` | 58 | 10.27 |
| Krea-2 `archetype` | `Models\loras\Krea2\archetype\` | 1 | 0.21 |
| Krea-2 `characters` | `Models\loras\Krea2\characters\` | 85 | 17.89 |
| Krea-2 `control` | `Models\loras\Krea2\control\` | 2 | 1.02 |
| Krea-2 `style` | `Models\loras\Krea2\style\` | 23 | 8.83 |
| **MOSS** *(edit/control/distill/slider + RLY)* | `Models\loras\MOSS\` | 24 | 5.24 |

`Krea2\characters\` holds 85 weights (17.89 GB) and `Krea2\` totals 169 weights (38.23 GB).
`Models\loras\MOSS\` holds 24 unique weights (5.24 GB): 10 earlier root edit/control/distill/anatomy/eval weights
(`moss_image_edit_lora_rank_64_bf16`, `moss_image_color_depth_control`,
`moss_image_sft_4_steps_lora_v2_600_avg_rank_72_bf16`, `moss_image_edit_charref_v2`,
`breast_size_slider-moss-v1`, `RLY-MOSS-thighgap-v1-trigger-thighgap`,
`armV5-moss-edit-lora`, `moss_image_edit_hq_armV5`, `lenovo_moss`,
`Moss-RealismEnhancer-V1`), 7 community map-control LoRAs
(`moss_image_sft_{pose,depth,canny,lineart,normal,scribble,segmentation}_control_lora`,
hardlinked at the MOSS root and stored under `MOSS\control\`), plus 7 character LoRAs
under `Models\loras\MOSS\RLY_Thot\` (0.97 GB: Cora, Bea, Adeline, Irena, Roxy, Helena, Jada —
kept strictly off `Models\loras\Krea2\characters\RLY_Thot\`). The MOSS **speech** shelf under
`Models\moss-tts\` is unrelated and untouched. LoRA discovery is dynamic (LoRA Manager) — a LoRA
missing from a saved workflow is **not** evidence it is unused.

## Auxiliary weights (not image hosts)

| Purpose | Root | Weights | GB |
|---|---|---:|---:|
| Text encoders (Gemma4 / MiniMax / Qwen3.5 / Qwen3-VL / T5Gemma + `Krea-2/` heretic INT4/INT8) | `Models\text_encoders\` | 8 | 46.03 |
| VAEs (MiniMax music, SD `ae`, `qwen_image_vae`, `flux2-vae_small`) | `Models\vae\` | 4 | 0.98 |
| Geometry estimators (Depth Anything V2/V3 + MoGe 3) | `Models\geometry_estimation\` | 3 | 3.94 |
| Audio host — MiniMax music3 | `Models\diffusion_models\minimax-music3\` | 1 | 2.33 |

`checkpoints\`, `clip\` and `controlnet\` are **empty by design** as of 2026-12-09 (SDXL dual-CLIP,
`stable_audio_3_medium` and the xinsir SDXL ControlNet retired). The folders stay because
`extra_model_paths.yaml` maps them — do not re-seed them with SDXL. See
`_archive\2026-12-09_retired_weights_aux\MANIFEST.md`.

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
| Flux2-Klein, Z-Image | retired 2026-12-09 | `Models\_archive\2026-12-09_stale_audit\MANIFEST.md` — the last Flux2 artefact (`flux2-vae.safetensors`, 320.6 MiB) was **deleted** 2026-12-09 (sha256 `868FE7B3…CE8F3`, re-fetch in the manifest) after the zero-risk audit proved nothing loads it; `qwen_image_vae` was **restored** to `Models\vae\` on 2026-12-09 (Krea-2 is Qwen-Image-architecture; 70 workflows load it) |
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

Get-ChildItem Models\diffusion_models\MOSS -Recurse -File |
  Where-Object { $_.Extension -in '.safetensors','.gguf' } |
  Measure-Object Length -Sum | Select-Object Count,@{n='GB';e={[math]::Round($_.Sum/1GB,2)}}

# authoritative per-file index (hashes + sidecars)
python Models/refresh_model_index.py
```

`python scripts/check_knowledge.py` verifies that every `Models\...` path cited by a tracked doc is
declared in this file, so a stale host reference fails CI instead of misleading a session.

