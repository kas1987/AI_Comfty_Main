# NSFW Pipeline Checkpoint Library

## Learning guides

Concept notes for ComfyUI and Stable Diffusion live in the separate [learning library](learning/INDEX.md). It covers workflow anatomy, precision and quantization, prompting, camera language, and LoRAs. These guides do not replace the checkpoint score and findings records below.

Source: `library/checkpoints.json`  
**PeriodFocus human scores (SoT):** `scripts/nsfw_periodfocus_*_human_scores.json` + `nsfw_periodfocus_combined_leaderboard.json`  
**Tier ladder / ckpt fit:** `tests/Challenges/TIER_LADDER.md` + `library/checkpoint_tier_fit.json`  
VLM scores: `library/nsfw_vlm_scores.json` — **do not trust alone** (PeriodFocus VLM rubber-stamped all 5s)  
Human viewer: `http://127.0.0.1:8788/` via `serve_nsfw_scoreboard.py`

**Live Women/NSFW hosts (2026-10-05+):** Screening Triad = **CRP v17 · CRP v18 · Perfection ILXL** ([`CONTEXT.md`](../CONTEXT.md)). **PR23 / ponyRealism ULTRA are out of Triad** for cast, detail, acts, and char LoRA (train pin CRP v18). Tables below are **hist** PeriodFocus / tier ladders — do not treat `pony_ultra` as the default workhorse.

## PeriodFocus (2026-10-03, human review) — hist era-photo ladder

Suite: 8 eras × 9 ckpts (seed 42042, 896×1152, no LoRAs, family-specific prompts). **72 images graded visually.**

| Rank | ID | Family | Avg |
|---|---|---|---|
| 1 | **pony_ultra** | pony | **3.75** |
| 2–4 | pony_v23 / biglove / realism_bsy_il | pony / pony / illustrious | 3.50 |
| 5 | ultra_bsy | sdxl | 3.38 |
| 6 | mop | sdxl_dmd | 3.13 |
| 7 | pmp6 | pony | 3.00 |
| 8 | xxxray | sdxl_dmd | 2.75 |
| 9 | realistic_digital | sdxl | 2.13 |

**Picks:** `pony_ultra` for NSFW period photo. Alts: `pony_v23`, `biglove` (1920s), `realism_bsy_il` (medieval). SDXL photo: `ultra_bsy`. Avoid `realistic_digital` for multi-subject/night; avoid MoP/xxxRay when you need photoreal night or diner.

## T2–T4 bare ladder (2026-10-03, human review) — top 5

Policy: [`../tests/Challenges/TIER_LADDER.md`](../tests/Challenges/TIER_LADDER.md)  
Fit table: [`checkpoint_tier_fit.json`](checkpoint_tier_fit.json)  
Rollup: [`../scripts/nsfw_tier_ceiling_TOP5_BARE.json`](../scripts/nsfw_tier_ceiling_TOP5_BARE.json)  
LoRA lanes: [`../scripts/nsfw_lora_family_lanes.json`](../scripts/nsfw_lora_family_lanes.json)  
Per-ckpt: `scripts/nsfw_tier_ceiling_{ckpt}.json` + `nsfw_t{2,3,4}_bare_{ckpt}_human_scores.json`

| Rank | ID | Family | T2 | T3 | T4 | Overall |
|---|---|---|---:|---:|---:|---:|
| 1 | **ultra_bsy** | sdxl | 3.42 | 3.0 | 2.33 | **2.92** |
| 2 | pony_v23 | pony | 3.25 | 2.4 | 2.33 | 2.79 |
| 3 | realism_bsy_il | illustrious | 3.25 | 2.5 | 2.0 | 2.58 |
| 4 | pony_ultra | pony | 3.0 | 2.3 | 2.0 | 2.5 |
| 5 | biglove | pony | 2.67 | 2.3 | 2.33 | 2.43 |

**Dropped:** `mop` (archive scores only).

**Archive ckpts missing from disk** (Best Practices / Catalog / Folders CSV vs current Models+Pipeline): see [`../scripts/nsfw_missing_archive_checkpoints.json`](../scripts/nsfw_missing_archive_checkpoints.json). Default: do not re-download for top-5. Only *maybe* `CyberRealisticPony_V16` if re-scoring eth32 on the original ckpt.
**Universal LoRA ceilings:** true DAP / DPP / TAP / TPP / DVP+DAP / exact gangbang counts.  
**Rare bare wins:** `ultra_bsy` readable vag+anal DP; `biglove` anal-toy + DAP_Side DP.  
**LoRA next:** family-lane fine-tune — Pony uses `models/loras/Pony` (deep acts/); SDXL/IL use `models/loras/SDXL` (thinner). Within-family lift only; not cross-comparable.  
**Pony catalog:** [`../scripts/nsfw_pony_lora_catalog.json`](../scripts/nsfw_pony_lora_catalog.json) + [`queue_pony_lora_catalog.py`](../scripts/queue_pony_lora_catalog.py) — solo awareness pass on all 3 Pony ckpts (notes in `nsfw_pony_lora_catalog_notes.json`).

**vs legacy:** [`../scripts/nsfw_bare_vs_legacy_correlation.json`](../scripts/nsfw_bare_vs_legacy_correlation.json) — DAP/multi-pen gate confirmed; spit-roast better bare on Pony than ethnicity notes; PeriodFocus rank ≠ act rank (`ultra_bsy` wins acts).

## VLM stack

| Role | Model |
|---|---|
| Primary scorer | Qwen3-VL-8B-Instruct-abliterated-v2 (`vlm-instruct`) |
| Captions | Qwen3-VL-8B-Abliterated-Caption-it (`vlm-caption`) |

## Active set (queue)

| ID | Lane | PeriodFocus | Notes |
|---|---|---|---|
| pony_ultra | women_specialist | 3.75 | Primary period photo |
| pony_v23 | women_specialist | 3.50 | Solid night/hands |
| biglove | generalist | 3.50 | Best Pony 1920s |
| realism_bsy_il | nsfw_photo | 3.50 | Best medieval |
| ultra_bsy | nsfw_photo | 3.38 | Best pure SDXL |
| mop | nsfw_specialist | 3.13 | Era OK; night cel-fail |
| pmp6 | nsfw_specialist | 3.00 | Weakest Pony |
| xxxray | nsfw_specialist | 2.75 | Same night drift as MoP |
| realistic_digital | nsfw_photo | 2.13 | Archived for period photo |

Pending: lucent (not in queue script yet)

## Persona subjects

Subject identity / face / acts: `D:\.101_Persona_Metadata_Atlas` — see [`../ATLAS.md`](../ATLAS.md).

## Findings trust

Registry: [`findings_registry.json`](findings_registry.json) · Index: [`../FINDINGS_INDEX.md`](../FINDINGS_INDEX.md) · Append: [`findings.jsonl`](findings.jsonl)

```powershell
python scripts/findings_status.py
```

## Run

See `.70_NSFW_Pipeline/README.md`.
