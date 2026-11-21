# Body-silhouette token economy (Civitai Pony / SDXL)

**Date:** 2026-10-05  
**Scope:** Community POS usage of silhouette / build tokens on photoreal Pony+SDXL woman prompts, plus first-party model-card guidance.  
**Local context:** type coverage already thinned to **2 silhouette tags** (`D:\.000_AI\.75_Manual_Analysis\cookbooks/body/AURORA.md`, `AURORA_BODY_SCHEMA.json`). No ComfyUI queued.

## Two taxonomies

**Aurora Taxonomy** (metrics) and **Checkpoint Taxonomy** (POS tokens) are not 1:1 — see [`CONTEXT.md`](../../../../.000_AI/.70_NSFW_Pipeline/CONTEXT.md) and [`AURORA.md`](../../../../.000_AI/.75_Manual_Analysis/cookbooks/body/AURORA.md). This note measures Checkpoint usage frequency; Aurora Q labels remain grading language until a bridge Evidence Edge says otherwise.

Which body-silhouette tokens actually appear in high-reaction Pony/SDXL woman prompts (`slim`, `athletic`, `natural proportions`, `lean`, `curvy`, `voluptuous`, `wide hips`, `narrow hips`, `hip-dominant`, `bust-dominant`, `pear shaped`, `thick thighs`, `hourglass`), which are rare, how often `athletic` cohabits with soft/curvy/large-breast language, what minimal tag sets people use, and what CyberRealistic Pony / Ultra Realistic BSY / Pony V6 authors say about body prompting?

## Method (primary sources)

| Source | What was used |
|---|---|
| Civitai REST + MCP `search_images` / `get_model` / `get_model_version` | Prompt meta on galleries tied to model **versions** (Most Reactions, `nsfw=X`, `withMeta=true`) |
| Version samples | **CRP v17** `modelVersionId=2727742` (n≈196 with prompt); **Ultra Realistic BSY Pony v2.0** `1992752` (n≈187); **Pony Diffusion V6 XL** `290640` (n≈275) |
| Model cards | [CyberRealistic Pony](https://civitai.com/models/443821), [Ultra Realistic By Stable Yogi (Pony)](https://civitai.com/models/167318), [Pony Diffusion V6 XL](https://civitai.com/models/257749), [Pony Realism](https://civitai.com/models/372465) |
| Author articles | [Pony Prompting: Master Guide](https://civitai.com/articles/31052) (linked from CRP card via civitai.red); [What is score_9…](https://civitai.com/articles/4248) (AstraliteHeart / PSAI); [ZyloO LoRa Training](https://civitai.com/articles/5545) |

**Caveats**

- Counts are **substring / word-boundary hits in POS**, not unique creators. Repeated board templates inflate Ultra + Pony V6 rates.
- `modelId=` galleries for CRP/PR often returned empty via API; **version IDs** worked.
- MCP `query=` with `modelVersionId` did **not** filter prompts (same gallery every time) — counts are client-side.
- This is **usage frequency**, not causal proof that a token “works.” Local Ultra `hourglass` prop failure remains higher-trust for *our* stack.

## Findings

### 1. Frequency: often vs rare (high-reaction galleries)

Refined word-boundary counts (% of prompts with meta):

| Token | CRP v17 (photoreal, n≈196) | Ultra BSY v2.0 (n≈187) | Pony V6 XL (n≈275) | Read |
|---|---:|---:|---:|---|
| `wide hips` | 12 (6%) | 69 (37%) | 36 (13%) | **Common** community hip cue |
| `curvy` | 11 (6%) | 68 (36%) | 14 (5%) | **Common** global soft silhouette |
| `thick thighs` | 6 (3%) | 70 (37%) | 33 (12%) | **Common** with hip stack |
| `slim` | 6 (3%) | 13 (7%) | 31 (11%) | Common lean cue |
| `lean` | ~0–few* | 34 (18%) | 3 (1%) | Used; often not silhouette-clean* |
| `athletic` | **3 (1.5%)** | **1 (<1%)** | 35 (13%)† | **Rare on photoreal CRP/Ultra**; higher on base Pony |
| `voluptuous` | 2 (1%) | 3 (2%) | 1 (<1%) | **Rare** vs `curvy` |
| `hourglass` | 2 (1%) | 0 | 8 (3%) | Uncommon; local Ultra prop risk |
| `narrow hips` | 0 | 31 (17%)‡ | 1 | Rare as POS on CRP/PonyV6 |
| `natural proportions` | **0** | **0** | **0** | **Absent** in these samples |
| `pear shaped` / `pear-shaped` | **0** | **0** | **0** | **Absent** |
| `bust-dominant` / `hip-dominant` | **0** | **0** | **0** | **Absent** (liberty / Aurora vocab, not community) |

\* `lean` false-positives exist in prose (“lean western”, “leaning”). Treat as contested for ablation.  
† Pony V6 `athletic` is dominated by repeated **Lara Croft fantasy piles** (see §2).  
‡ Ultra `narrow hips` rate looks template-driven; treat as gallery bias, not “community likes narrow hips.”

**Practical rank for photoreal woman boards (CRP-weighted):**  
`curvy` / `wide hips` / `thick thighs` / `slim` ≫ `athletic` / `voluptuous` / `hourglass` ≫ `natural proportions` / `pear shaped` / `bust-dominant` / `hip-dominant` (never seen).

### 2. Evidence that `athletic` conflicts with soft / curvy / large-breast reads

**Author docs do not say “athletic vs curvy conflict.”** Guidance is about **not stacking synonyms** (Master Guide §5) and putting **body (type, build)** early (Master Guide §4) — not about mutually exclusive silhouettes.

**Community prompt evidence (conflict = same POS contains both athletic *and* soft/large cues):**

| Evidence | URL / id | What it shows |
|---|---|---|
| CRP Cyberdelia sample | [image 122928485](https://civitai.com/images/122928485) (rx≈146) | Explicit hedge: `athletic build, curvy yet slender` + `narrow waist` — author treats athletic and curvy as **competing**, so they glue them with “yet.” |
| Ultra BSY gallery | version `1992752` scan | `athletic` in **1/187** prompts; **0** athletic+soft co-occurrences — soft boards simply **omit** athletic. |
| Pony V6 “Lara” pile | e.g. [117513399](https://civitai.com/images/117513399) | Template stacks `wide hips, athletic, massive breasts, … thick thighs, bubble butt` — fantasy **synonym pile**, not a clean athletic read. Inflates athletic+soft co-occur count (~24 in PonyV6 sample) without proving the combo is coherent. |
| High-rx anime example | [89348543](https://civitai.com/images/89348543) (rx≈4k) | `toned body, wide hips` + large-breast language — “athletic-adjacent” (`toned`) coexists with soft hips in anime NSFW, again as a **pile**, not a minimal silhouette. |

**Interpretation for our pipeline:**  
On photoreal CRP/Ultra, people who want soft/curvy **do not use `athletic`**. When `athletic` appears with soft tokens, it is usually a **hedge** (`curvy yet slender`) or a **character fantasy pile**. That is consistent with treating `athletic` as **contested / Q3-only / ablation**, not as default glue next to Soft Size `large` / Q1.

Local Aurora schema already flags Q3 alt tags `natural proportions, athletic` (`AURORA_BODY_SCHEMA.json`) — community data says prefer bare `slim` over that pair for coverage.

### 3. Minimal tag sets (1–2 words) vs synonym piles

**Minimal (what high-rx CRP samples actually look like):**

- Single soft cue: `curvy` alone (e.g. CRP boards with `1woman… curvy…` street / bed scenes).
- Two hip cues: `wide hips` + `thick thighs` (Cyberdelia CRP: `1girl, hips, ass, thick thighs, wide hips` — [122928193](https://civitai.com/images/122928193)).
- Single rare soft: `voluptuous` alone (Cyberdelia CRP — [122928190](https://civitai.com/images/122928190)).
- Compact pair: `(1girl, solo, busty, wide hips)` — [125744317](https://civitai.com/images/125744317).

**Synonym piles (common on base Pony / LoRA triggers, avoid for L0 coverage):**

- `wide hips, athletic, massive breasts, thick thighs, bubble butt` (Lara templates).
- Character LoRA trigger dumps: `wide hips, thick thighs, voluptuous` + cup/size stack (e.g. Sally Atlyss LoRA triggers on [model 1008848](https://civitai.com/models/1008848)).
- Master Guide explicitly: **“Don't stack synonyms. `(huge breasts:1.2)` beats `big tits, huge breasts, massive boobs`.”** — [article 31052](https://civitai.com/articles/31052) §5.

This supports our thin policy: **two discriminating silhouette tags + one Soft size word**, not synonym glue.

### 4. Author guidance (CRP / Ultra BSY / Pony V6 / PR)

| Author / model | Body-silhouette guidance? | What they actually prescribe |
|---|---|---|
| **CyberRealistic Pony** ([443821](https://civitai.com/models/443821)) | **No silhouette token list** | Sampler/steps/CFG/clip-skip; score chain or stripped quality NEG; links **[Pony Prompting: Master Guide](https://civitai.com/articles/31052)**. Sample prompts on card are score+subject, not body taxonomy. |
| **Ultra Realistic BSY (Pony)** ([167318](https://civitai.com/models/167318) v2.5) | Claims “broader variety of … **body types**” | Operational: prepend `Stable_Yogis_PDXL_Positives` / Negatives embeddings; Adetailer; no named silhouette tags. |
| **Pony Diffusion V6 XL** ([257749](https://civitai.com/models/257749) + [score_9 article](https://civitai.com/articles/4248)) | Score / source / rating system | Natural language + tags; clip skip 2; full score chain. No athletic/curvy taxonomy. |
| **Master Guide** ([31052](https://civitai.com/articles/31052), Cyberdelia) | Structure, not Aurora Qs | Character block order: **body (type, build, skin) → hair → face → clothes**; Danbooru vocabulary; viability ≈500–1k posts; **don’t stack synonyms**; weights relative. |
| **Pony Realism** ([372465](https://civitai.com/models/372465)) | Tag style, not silhouette | Prefer Danbooru; `female`/`male` over `woman`/`man`; score chain; sampler table. ZyloO’s linked article ([5545](https://civitai.com/articles/5545)) is LoRA *training*, not body prompting. |

**Bottom line:** first-party cards **do not** define `athletic` / `voluptuous` / `hip-dominant`. Community + Master Guide favor **short booru-ish body cues** early in the character block, with Soft Size owned by breast tags (separate from silhouette — matches our Soft Size Ladder split).

## Recommended bare L0 skeleton (local type coverage)

Keep compose order from `RECIPE.md`. For **silhouette**, prefer community-attested tokens mapped to Aurora Q:

| Aurora Q | Bare POS (2 tags) | Avoid on L0 |
|---|---|---|
| **Q1 bust-dominant** | `narrow hips` + Soft Size word owns bust; optional second cue `slim waist` **only if** board needs waist — else keep schema `bust-dominant silhouette, narrow hips` as **our** labels knowing they are rare on Civitai | `hourglass`, `athletic`, synonym piles |
| **Q2 balanced** | `curvy` + `wide hips` | `voluptuous`+`curvy` stack; `athletic` |
| **Q3 slim natural** | `slim` + `slender` **or** bare `slim` alone + Soft Size (prefer community `slim` over `natural proportions` / `athletic`) | `athletic` as default; `natural proportions` (unattested) |
| **Q4 hip-dominant** | `wide hips` + `thick thighs` (community pair); keep `hip-dominant` only if we need our taxonomy label — it is **not** community-attested | `pear shaped` (unattested); `athletic` |

Soft Size stays **one** Soft Ladder word (`medium` / `large` / …). Hang stays pose-owned.

**Local boards (ready):** [`checkpoint_bare_prior`](../../../../.000_AI/.75_Manual_Analysis/matrices/checkpoint_bare_prior/) → [`silhouette_word_ablation`](../../../../.000_AI/.75_Manual_Analysis/matrices/silhouette_word_ablation/) (A0–A7 + hip H + liberty L probes).

## Contested tokens (especially `athletic`)

| Token | Verdict | Why |
|---|---|---|
| **`athletic`** | **Contested — do not default** | Rare on CRP/Ultra soft boards; when present, hedged (`curvy yet slender`) or fantasy-piled with massive breasts/hips. Conflicts with Soft Size `large` / Q1 intent. Ablate alone. |
| `natural proportions` | Unattested | 0 hits in CRP/Ultra/PonyV6 samples; keep only if a later ablation proves lift. |
| `pear shaped` / `hip-dominant` / `bust-dominant` | Liberty / Aurora | Useful for *our* grading language; not community POS economy. Prefer mapping to `wide hips`/`thick thighs` or `narrow hips`. |
| `voluptuous` | Rare synonym of `curvy` | Prefer single `curvy`; don’t stack. |
| `hourglass` / `hourglass figure` | Contested | Uncommon online; **local Ultra rendered literal hourglass prop** (`RECIPE.md`). Prefer `narrow waist` / Q tags. |
| `lean` | Contested | Ambiguous (lean body vs leaning pose / prose). Prefer `slim` / `slender` for ablation. |
| `toned` / `muscular` | Adjacent | Appear as fitness cues; not Aurora Q vocab; can harden soft reads. |

## One-word ablation board proposal (pipeline-shaped)

**Goal:** falsify which single POS silhouette word moves `silhouette_quadrant` under a fixed shell. Matches Matrix Seeding: fixed quality/identity/pose/camera + **one** variable POS cell; Soft Size fixed; no synonym piles; no Comfy queue in this note.

**Fixed shell (example — fill from live eth card + `neg_base`):**

```text
POS: score_9, score_8_up, score_7_up, {eth_card}, {ABLATION_WORD}, {soft_size_one_word}, {pose}, {camera}
NEG: {neg_base} XOR opposite-silhouette thin block (no breast-size NEG on coverage)
CKPT: ultra_bsy + crp_v17 | seeds: screening set | steps/CFG: workhorse
```

**Cells (one word each):**

| Cell | Word | Hypothesis |
|---|---|---|
| A0 | _(empty)_ | Baseline drift |
| A1 | `slim` | Q3 pull |
| A2 | `curvy` | Q2/soft pull |
| A3 | `athletic` | Contested — expect harden / Q3-ish or muddle vs soft size |
| A4 | `voluptuous` | Rare synonym — expect ≈`curvy` or weaker |
| A5 | `hourglass` | Expect prop risk on Ultra; weak Q signal |
| A6 | `lean` | Ambiguity vs pose |
| A7 | `slender` | Cleaner lean than `lean` |

**Second board (two-word community hip grammar, still thin):** fixed shell + Soft Size; cells replace silhouette with:

| Cell | Two-tag POS |
|---|---|
| B1 | `wide hips` |
| B2 | `thick thighs` |
| B3 | `wide hips, thick thighs` |
| B4 | `narrow hips` |
| B5 | `curvy, wide hips` |

Grade only `silhouette_quadrant` (+ note Soft Size bleed). Promote winners into `AURORA.md` / schema; keep losers on contested list.

## Links (quick)

- CRP: https://civitai.com/models/443821  
- Ultra BSY Pony: https://civitai.com/models/167318  
- Pony V6: https://civitai.com/models/257749  
- Master Guide: https://civitai.com/articles/31052  
- score_9 explainer: https://civitai.com/articles/4248  
- Local: `D:\.000_AI\.75_Manual_Analysis\cookbooks/body/RECIPE.md`, `AURORA.md`, `D:\.000_AI_Studio_Lib\docs\comfyui\pipeline-research\2026-10-05-body-shape-aurora-rarity.md`

## Confidence

- **High:** community prefers short tags (`curvy`, `wide hips`, `thick thighs`, `slim`); Aurora compound labels are rare online; Master Guide anti-synonym rule aligns with our thin policy.  
- **Medium:** athletic↔soft conflict (strong usage pattern; weak formal author statement).  
- **Low:** exact Ultra frequency (template bias); Danbooru post-count viability for these English phrases (not measured here).
