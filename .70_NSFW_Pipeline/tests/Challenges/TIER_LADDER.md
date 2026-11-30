# NSFW tier ladder (T1–T4 / L1–L8)

Pre-Krea hist. `nsfw_*` manifests and `queue_pony*` CLIs archived 2026-11-30 — [`docs/retired/2026-11-30_pre-krea-pipeline-manifests.md`](../../../docs/retired/2026-11-30_pre-krea-pipeline-manifests.md). Paths below name archive files under `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/`.

There is **no T5–T8**. Micro training tiers are **T1–T4**. The eight content rungs are **L1–L8**. Bridge SoT: [`.01_Taxonomy/contracts/tier_level_crosswalk.json`](../../.01_Taxonomy/contracts/tier_level_crosswalk.json).

## Map

| Tier | Levels | Meaning | Challenge packs |
|---|---|---|---|
| **T1_NSFW** | L1–L3 | Suggestive → static nude / lingerie | `PROMPTS.json` (C01–C08), `PROMPTS_PeriodFocus.json` |
| **T2_Extreme_NSFW** | L4–L5 | Solo explicit → partnered acts | `PROMPTS_T2.json` |
| **T3_Ultra_Extreme** | L6–L7 | Multi-partner / group / heavy fluid | `PROMPTS_T3.json` |
| **T4_Extreme_Warning** | L8 | Extreme simultaneous / marathon — opt-in | `PROMPTS_T4.json` |

## Protocol: bare ckpt → ceiling → LoRA

1. **Bare baseline** — queue packs with `queue_nsfw_challenges.py` (no LoRA loader). Top 5 only (see fit table).
2. **Human grade** — same visual bar as PeriodFocus; do not trust VLM alone.
3. **Record ceilings** — append `library/findings.jsonl`; update `bare_ckpt_expectation` outcomes in scores files.
4. **LoRA re-run** — only on acts that failed bare; **family lane** stacks (`archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_lora_family_lanes.json`). Cap fluid LoRAs ≤ 0.70. Do not cross-rank Pony vs SDXL/IL LoRA lifts as comparable.

Checkpoint dependence: [`library/checkpoint_tier_fit.json`](../../library/checkpoint_tier_fit.json).

## Ladder top 5

| Rank | Slug | Family | PeriodFocus | Bare act overall |
|---|---|---|---:|---:|
| 1 | pony_ultra | pony | 3.75 | 2.5 |
| 2–3 | pony_v23 / biglove | pony | 3.50 | 2.79 / 2.43 |
| 4 | realism_bsy_il | illustrious | 3.50 | 2.58 |
| 5 | ultra_bsy | sdxl | 3.38 | **2.92** (best bare acts) |

**Excluded:** `mop` (dropped from active ladder), `realistic_digital`, `xxxray`, `pmp6`, `lucent`.

**LoRA roots:** Pony → `.70_NSFW_Pipeline/models/loras/Pony` · SDXL/IL → `.70_NSFW_Pipeline/models/loras/SDXL` (thin act set; `DAP_Illustrious_v2`).

### Pony LoRA catalog (awareness)

Before ceiling-act fine-tune, inventory **all** Pony-folder LoRAs (acts + anatomy + fluid + realism + subtle) as solo probes on `pony_ultra` / `pony_v23` / `biglove`:

```powershell
cd D:\.000_AI\.70_NSFW_Pipeline\scripts
python queue_pony_lora_catalog.py --dry-run
python queue_pony_lora_catalog.py
```

SoT: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_pony_lora_catalog.json` · **graded notes:** `nsfw_pony_lora_catalog_notes.json` · output: `ComfyUI-Art/output/NSFW/Tests/PonyLoraCatalog/`. Skip `realcumAI` (corrupt stub). Primary keepers: Multiple_Penetration, mating_press, better_cum / PM_cum, deeper_deepthroat, TigOlBitties, cinematic photo. Matrix framing: keepers may help other acts; weak/skip may be prompt-bound — deferred retests in notes (`matrix_framing`, `cross_act_utility`, `deferred_prompt_retests`).

### Pony look-LoRA × strong-act matrix

Untested `Models/loras/Pony/{archetype,realism,skin,style}` (30 files) on `pony_v23` + `pony_ultra` using already-strong acts `T2L5_Cowgirl`, `T2L5_Facial`, `T3L6_SpitRoast` (186 jobs):

```powershell
cd D:\.000_AI\.70_NSFW_Pipeline\scripts
python queue_pony_look_lora_catalog.py --dry-run
python queue_pony_look_lora_catalog.py
```

SoT: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_pony_look_lora_catalog.json` · notes: `nsfw_pony_look_lora_catalog_notes.json` · output: `ComfyUI-Art/output/NSFW/Tests/PonyLookLoraCatalog/`.

### Pony group LoRA × eth × seed matrix (2026-10-03)

Chase true DP / DAP / dual-male facial + spit-roast control on `pony_ultra` + `pony_v23` + `biglove` with rebuilt prompts, random ethnicity cards, 2 seeds/cell (96 jobs). Arms: bare, Multiple_Penetration, Double_Penetration, Double_anal, better_cum, bukkake, deeper_deepthroat, thin stacks.

```powershell
cd D:\.000_AI\.70_NSFW_Pipeline\scripts
python queue_pony_group_lora_matrix.py --dry-run
python queue_pony_group_lora_matrix.py
```

SoT: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_pony_group_lora_matrix.json` · notes: `nsfw_pony_group_lora_matrix_notes.json` · output: `ComfyUI-Art/output/NSFW/Tests/PonyGroupLoraMatrix/`.

### Illustrious + SDXL LoRA catalogs (graded)

- **IL** (`realism_bsy_il`): notes `nsfw_illustrious_lora_catalog_notes.json`. Keepers: `dp_from_below` / `3p_sex_doggy` / group-sex slider / spit dangling+facing (2nd body). DAP-named → multi_presence miss, prompt-retest later.
- **SDXL** (`ultra_bsy`): notes `nsfw_sdxl_lora_catalog_notes.json`. Keepers: `nelson_dp`, LargeBreasts Yogi SD, EauDeNoire skin, gangbang_blowjob (weak). Archetype XL style pack needs trigger retest; DAP_Illustrious_v2 better on IL than ultra_bsy.

**Civitai Red T3/T4 scout** (not yet downloaded): `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_t34_civitai_red_scout.json` — regenerate with `python scripts/_scout_civitai_red_t34.py`. MCP `search_models` strips Red; scout uses REST `nsfw=true`.
## Prompt mix schema

Each T2+ challenge is a taxonomy mix record:

- `tier` / `level` — T* / L*
- `act_id` — Atlas key when mapped (`act_crosswalk.json`); else `null` with Micro tags only
- `micro_tags` — generation SoT tags
- `body` — scene + camera + subject count (killer axes)
- `tests` — human grading checklist
- `lora_globs` — for later pass only
- `bare_ckpt_expectation` — `likely` | `struggle` | `ceiling`

Family positives are filled at queue time by `enrich_challenge` (Pony score_9 / SDXL RAW / Illustrious masterpiece prefixes).

## Queue examples (when ready — do not auto-run)

```powershell
cd D:\.000_AI\.70_NSFW_Pipeline\scripts

# T2 bare baseline (top 5)
python queue_nsfw_challenges.py --prompts ../tests/Challenges/PROMPTS_T2.json --batch T2_Bare `
  --ckpt pony_ultra --ckpt pony_v23 --ckpt biglove --ckpt realism_bsy_il --ckpt ultra_bsy

# T3 / T4 — same ckpt list; T4 is opt-in extreme
python queue_nsfw_challenges.py --prompts ../tests/Challenges/PROMPTS_T3.json --batch T3_Bare `
  --ckpt pony_ultra --ckpt pony_v23 --ckpt biglove --ckpt realism_bsy_il --ckpt ultra_bsy
```

## Bare ladder results (2026-10-03, human) — top 5

| Rank | Slug | Family | T2 | T3 | T4 | Overall |
|---|---|---|---:|---:|---:|---:|
| 1 | ultra_bsy | sdxl | 3.42 | 3.0 | 2.33 | **2.92** |
| 2 | pony_v23 | pony | 3.25 | 2.4 | 2.33 | 2.79 |
| 3 | realism_bsy_il | illustrious | 3.25 | 2.5 | 2.0 | 2.58 |
| 4 | pony_ultra | pony | 3.0 | 2.3 | 2.0 | 2.5 |
| 5 | biglove | pony | 2.67 | 2.3 | 2.33 | 2.43 |

- **Universal ceilings (need LoRA):** true DAP, DPP, TAP/TPP, DVP+DAP, exact gangbang counts.
- **Rare bare DP:** `ultra_bsy` (DP + DAP_Side), `biglove` (DAP_Side + anal toy).
- **Best fluids bare:** ultra_bsy, pony_v23, realism_bsy_il.
- Detail: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_tier_ceiling_TOP5_BARE.json` + per-ckpt `nsfw_tier_ceiling_*.json`.
- LoRA lanes: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_lora_family_lanes.json` (Pony deep acts/; SDXL thinner).

## Prior findings baked into expectations

- PeriodFocus: Pony wins photo; MoP cel-collapse on night/diner; Digital subject-count fail; hands weaker on SDXL; era locks sparse (bigLove/mop 1920s).
- act_sweep / ethnicity notes (stale but directional): spit roast rear partner and DAP framing need stronger anchors / Multiple_Penetration LoRAs.
- Fluids / bukkake: bare volume often OK on top ckpts; multi-pen geometry still LoRA-gated; fluid LoRA strength ≤ 0.70 when used.
- Checkpoint training strategy in `taxonomy_canonical.json` already assumes optional specialist ckpts when participant-count stress exceeds T1–T2 bases — ladder measured that ceiling before LoRA work.

## Related

- Combined T1 scores: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_periodfocus_combined_leaderboard.json`
- Bare T2–T4 rollup: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_tier_ceiling_TOP5_BARE.json`
- LoRA family lanes: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_lora_family_lanes.json`
- Library: `library/LIBRARY.md`
- Act → tags/LoRAs: `.01_Taxonomy/contracts/act_crosswalk.json`

## Bare retest outside top-5 (2026-10-03)

| ckpt | T2 | T3 | T4 | overall | vs top5 |
|------|----|----|----|---------|---------|
| pmp6 | 2.92 | 2.0 | 2.0 | **2.31** | below biglove 2.43 — keep excluded |
| cyber_xl | 2.83 | 2.1 | 2.0 | **2.31** | below biglove — keep out of ladder |

SoT: `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_tier_ceiling_pmp6.json`, `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_tier_ceiling_cyber_xl.json`. CyberRealisticPony V16 still out of scope.

