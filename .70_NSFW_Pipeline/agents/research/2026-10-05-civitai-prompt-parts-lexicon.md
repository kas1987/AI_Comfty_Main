# Civitai prompt-parts lexicon (Camera / Subject / Act / Quality / Negatives)

**Date:** 2026-10-05  
**Scope:** Community POS + NEG vocabulary on high-reaction **photoreal Pony + SDXL woman** images — **SFW and Soft/X** — clustered into `D:\.000_AI\.70_NSFW_Pipeline` [`PromptRecipe`](../../../../.000_AI/.70_NSFW_Pipeline/comfyui_harness/prompt_recipe.py) parts (`quality`, `subject`, `act`, `camera`, `negatives`).  
**Local context:** complements body-silhouette note [`2026-10-05-body-silhouette-token-economy-civitai.md`](2026-10-05-body-silhouette-token-economy-civitai.md). No ComfyUI queued; plan files untouched.

## Question

What camera, subject, act/pose, quality, and negative-prompt tokens do Civitai users actually put on woman images for CRP / Ultra BSY / Pony V6 / CyberRealistic XL — including SFW, not only NSFW?

## Method (primary sources)

| Source | What was used |
|---|---|
| MCP `user-civitai` `search_models` / `get_model` / `search_images` | Resolve model + version IDs; gallery discovery (Most Reactions, AllTime). Current MCP `search_images` schema has **no** `nsfw` / `withMeta` knobs and truncates prompts in tool text — IDs/discovery only. |
| Civitai REST `GET /api/v1/images` | Same method as prior silhouette note: `modelVersionId`, `sort=Most Reactions`, `period=AllTime`, `withMeta=true`, `nsfw=None|Soft|X`, paginate to **~220** items/band (≤8 pages). Full `meta.prompt` + `meta.negativePrompt` when present. |
| Client filter | Keep prompts matching woman cues: `1girl` / `1woman` / `woman` / `girl` / `female` / … (regex). Non-woman landscapes/animals drop out of % denominators. |
| Token hits | Word-boundary / phrase substring counts over POS (or NEG). **Usage frequency ≠ causal proof.** Template boards inflate some rates (called out). |

### Version lanes

| Lane | Model | Version ID | Card |
|---|---|---:|---|
| CRP v17 | CyberRealistic Pony [443821](https://civitai.com/models/443821) | **2727742** | v17.0 |
| Ultra BSY Pony v2.0 | Ultra Realistic By Stable Yogi (Pony) [167318](https://civitai.com/models/167318) | **1992752** | V2.0_FP16 (same ID as silhouette note) |
| Pony V6 XL | Pony Diffusion V6 XL [257749](https://civitai.com/models/257749) | **290640** | V6 start-with-this-one |
| CRXL v9.0 | CyberRealistic XL [312530](https://civitai.com/models/312530) | **2611295** | SDXL NL dialect |
| CRXL v10.0 | same | **2840768** | latest at fetch time |

**n (woman prompts with POS meta, after filter):**

| Lane | None (SFW) | Soft | X |
|---|---:|---:|---:|
| CRP v17 | 86 | 114 | 125 |
| Ultra BSY v2.0 | 123 | 149 | 191 |
| Pony V6 | 100 | 146 | 161 |
| CRXL v9 | 48 | 45 | 181† |
| CRXL v10 | 60 | 79 | 178 |
| **Pony pool** | **309** | **409** | **477** |
| **CRXL pool** | **108** | **124** | **359** |

† CRXL v9 **X** shows heavy board-template bias (`cinematic` ~76%, `smiling` ~59%, `high quality` ~59%) — treat as gallery contamination, not “community likes cinematic smiling.” Prefer CRXL **v10** + Soft/None for SDXL dialect.

**Caveats**

- Repeated author boards (Cyberdelia CRP demos, Stable_Yogi Ultra embeds, CRXL v9 X dumps) inflate rates.
- Age digits (`20`, `25`) and bare `young` are noisy; prefer `20s` / explicit `adult woman` language when composing.
- Many X images omit NEG meta → NEG % is among rows that *have* a negative string.
- REST intermittently 503’d; failed bands retried with backoff until filled.

## Dialect split: Pony Danbooru tags vs SDXL natural language

Heuristic dialect share (woman prompts):

| Pool | pony_tags | mixed_pony | sdxl_nl | mixed_other |
|---|---:|---:|---:|---:|
| Pony all bands (n=1195) | **62%** | 18% | 6% | 15% |
| CRXL all bands (n=591) | 13% | 13% | **22%** | **53%** |

**Read**

- **Pony photoreal (CRP / Ultra / V6):** Danbooru-ish stacks dominate — `score_9, score_8_up, score_7_up`, `1girl`, `solo`, `looking at viewer`. Ultra SFW mixes more NL + `Stable_Yogis_PDXL_Positives` embed preamble.
- **CyberRealistic XL:** Prefer **prose / NL** (`a woman…`, `photograph`, `close-up portrait`) and photo-quality words; `1girl` / score chain appear but are **minority** on SFW/Soft. Pony users still cross-pollinate CRXL X galleries with score tags.
- SFW vs Soft/X does **not** flip dialect on Pony (still tag-led). On CRXL, Soft stays NL-leaning; X pulls in more tag/mixed boards.

## Findings by PromptRecipe part

Counts below are **pooled % of woman prompts** (Pony = CRP+Ultra+V6; CRXL = v9+v10). Cite example images, not only aggregates.

### 1. Quality

| Token | Pony SFW | Pony Soft | Pony X | CRXL SFW | CRXL Soft | CRXL X† |
|---|---:|---:|---:|---:|---:|---:|
| `score_9` | 47% | **58%** | **57%** | ~8–12%* | 12% | 8% |
| `score_8_up` | **50%** | 57% | 55% | rare | 12% | 8% |
| `score_7_up` | 45% | 50% | 44% | rare | ~10% | 8% |
| `masterpiece` | 41% | 47% | 30% | **35%** | 21% | 9% |
| `best quality` | 17% | 24% | 23% | 21% | 16% | 8% |
| `beautiful` | 27% | 33% | 25% | **32%** | 25% | 19% |
| `photorealistic` / `photograph` | mid teens | mid | low–mid | **17% / 16%** | **21% / 18%** | low / 11% |
| `8k` | 25% | 19% | 11% | 27% | 26% | low |
| `raw photo` | rare in lex scan | rare | rare | uncommon | uncommon | uncommon |

\*CRXL SFW score_* mostly from LoRA/Pony-style cross-posts, not native CRXL dialect.

**Keepers — quality**

| Dialect | Prefer | Avoid as default glue |
|---|---|---|
| **Pony** | `score_9, score_8_up, score_7_up` (+ optional `score_6_up`); optional short `masterpiece, best quality` | Long synonym piles (`ultra detailed`×`highly detailed`×`8k`×`4k`) |
| **SDXL (CRXL)** | `photograph` / `photorealistic`, `masterpiece`, `sharp focus`, modest `8k` | Full Pony score chain unless deliberately testing cross-dialect |

**Examples:** CRP SFW [125035564](https://civitai.com/images/125035564); CRXL NL portrait [118016854](https://civitai.com/images/118016854); Ultra embed preamble [87295974](https://civitai.com/images/87295974).

### 2. Subject

| Token | Pony SFW | Pony Soft | Pony X | CRXL SFW | Notes |
|---|---:|---:|---:|---:|---|
| `1girl` | 36% | **55%** | **48%** | 19% | Pony identity anchor |
| `woman` | 44% | 43% | 43% | **79%** | SDXL identity anchor |
| `solo` | 32% | 33% | 17% | 22% | Drop on multi-subject X |
| `dress` | 29% | 28% | lower | 13% | Top SFW garment |
| `shirt` / `jeans` / `skirt` | mid | mid | mid | shirt ~11–15% Soft | Clothing owned in subject |
| `nude` / `naked` | low | low | **naked 21%** (Pony X) | nude rises on X | XOR with clothing in recipe |
| `freckles` | 18% | 18% | 23% | lower | Stable detail cue |
| `long hair` / `blonde` / `blue eyes` | high teens–30% | high | high | present | Hair/eyes common; not silhouette |
| `1woman` | rare | rare | rare | rises on CRXL X (~10%) | CRXL alt to `1girl` |

**Keepers — subject**

| Dialect | Prefer | SFW lock |
|---|---|---|
| **Pony** | `1girl, solo` + hair/eyes/skin + **one** garment or nude block | Outfit in subject + NEG nude (pipeline already does this) |
| **SDXL** | `woman` / `adult woman` + NL descriptors; `solo` when single | Prefer clothing nouns over `1girl` |

Age: community often writes `18yo` / `22 year old` / `20s` on Ultra/CRXL boards — treat as **gallery habit**, not a recipe recommendation (prefer adult framing).

### 3. Act / pose

| Token | Pony SFW | Pony Soft | Pony X | CRXL SFW/Soft |
|---|---:|---:|---:|---|
| `looking at viewer` | **23%** | **27%** | **25%** | low (~3–9%) — more NL “gaze” |
| `standing` | **22%** | 17% | **26%** | ~10–15% |
| `smile` / `smiling` | **28%** smile | 23% | 12% smile | smile ~15%; CRXL X `smiling` inflated by templates |
| `sitting` | 7% | 10% | 7% | 10–13% |
| `holding` | 11% | 8% | 5% | ~7–10% |
| `leaning` / `walking` | low | **9%** each Soft | mid | occasional |
| `cowboy shot` | see camera | — | — | rare |
| `lying` / `kneeling` / `all fours` | low | low | rise on X | rise on X |

**Keepers — act**

- Default SFW: `standing` or `sitting` + `smile` (or `smiling` in NL) + optional `looking at viewer` on Pony.
- Soft “lived-in”: add `walking` / `leaning` / `holding` (Ultra Soft shows this clearly).
- Do **not** put framing tags (`full body`, `cowboy shot`) in act — they belong in **camera** (see below). `looking at viewer` is dual-use (gaze + framing); pipeline may keep it in camera or act, but **dedupe**.

### 4. Camera

| Token | Pony all | CRXL SFW | CRXL Soft | Notes |
|---|---:|---:|---:|---|
| `looking at viewer` | **25%** | low | low | Pony staple |
| `cinematic` | 23% | **35%** | **36%** | Very common; weak specificity |
| `depth of field` | 20% | **28%** | **31%** | Strong photo cue |
| `portrait` | 15% | **28%** | **33%** | Face/upper bias |
| `film grain` | 11% | 9% | 11% | Photo texture |
| `cowboy shot` | **9%** Pony | rare | rare | **Pony framing keeper** |
| `85mm` | ~8% | **15%** | 12% | Top focal length |
| `full body` | ~7% | low | low | Framing; Soft Ultra higher |
| `bokeh` / `shallow depth` | mid | mid–high | high | CRXL Soft loves shallow DoF |
| `close-up` / `close up` | mid | **16%** | 9% | Portrait path |
| `from below` / `from above` / `from side` | low–mid; rise on X | low | low | Angle verbs more NSFW |
| `eye level` | rare | rare | rare | Almost unused |
| `35mm` / `50mm` | rare | 5–9% Soft | present | Secondary to 85mm |
| `pov` / `selfie` | low; rise X | selfie occasional | — | Act/camera edge |

**Keepers — camera**

| Dialect | Prefer | Rare / skip |
|---|---|---|
| **Pony** | `looking at viewer`, `cowboy shot` **or** `full body` **or** `upper body`/`portrait`, optional `85mm` / `film grain` / `depth of field` | `eye level`; stacking all framing tags |
| **SDXL** | `portrait` / `close-up` + `depth of field` / `shallow depth of field` + `85mm`; light `cinematic` | Relying on Pony `looking at viewer` alone; CRXL v9 X `cinematic` spam |

**Examples:** Ultra Soft framing boards often combine `85mm` + `film grain` + `full body`/`cowboy shot`; CRXL SFW NL [118016848](https://civitai.com/images/118016848) (athletic woman, freckles, pores — camera in prose).

### 5. Negatives

Among prompts **with** NEG meta:

| Token | Pony SFW | Pony Soft | Pony X | CRXL SFW | CRXL Soft |
|---|---:|---:|---:|---:|---:|
| `score_4` / `score_5` / `score_6` | ~49/48/39% | **67/66/61%** | **75/75/66%** | rare | rare |
| `worst quality` / `low quality` | ~53% | ~55% | ~50% | mid–high | mid |
| `bad anatomy` | **54%** | 51% | lower w/ missing NEG | **77%** | 58% |
| `watermark` | 53% | 57% | 53% | **68%** | **67%** |
| `ugly` / `deformed` / `blurry` | high | high | high | mid | mid–high |
| `bad hands` / `extra fingers` | common | common | common | common | common |
| `plastic` | low | low | low | **30%** SFW | lower |
| `cgi` / `3d` / `cartoon` | mid Ultra Soft | mid | mid | rise CRXL X | — |
| `child` / underage block | appears | appears | appears | appears CRXL X | — |

**Keepers — negatives**

| Dialect | Core NEG block |
|---|---|
| **Pony** | `score_6, score_5, score_4, worst quality, low quality, bad anatomy, bad hands, watermark, ugly, deformed, blurry` (+ source/rating strips if following Master Guide / card) |
| **SDXL** | `bad anatomy, bad hands, watermark, low quality, deformed, blurry` + photo-failure `plastic` / `cgi` when chasing photoreal; **no** score_4/5/6 unless mixed dialect |

Ultra boards often prepend **`Stable_Yogis_PDXL_Negatives`** (embedding) — see [167318](https://civitai.com/models/167318); that is model-specific, not a PromptRecipe string token.

## Recommended PromptRecipe skeletons (community-attested)

Aligned with `part_order = quality → subject → act → camera`.

### Pony photoreal (CRP / Ultra / V6) — SFW woman

```text
quality:  score_9, score_8_up, score_7_up
subject:  1girl, solo, <hair/eyes/skin>, <outfit>
act:      standing, smile
camera:   looking at viewer, cowboy shot, depth of field
negatives: score_6, score_5, score_4, worst quality, low quality,
           bad anatomy, bad hands, watermark, ugly, deformed, blurry, nude
```

Soft lived-in variant: swap act toward `walking` / `leaning` / `holding`; keep camera `full body` or `cowboy shot`.

### SDXL NL (CyberRealistic XL) — SFW woman

```text
quality:  photograph, photorealistic, masterpiece, sharp focus
subject:  woman, solo, <hair/eyes/skin>, <outfit>
act:      standing, smiling
camera:   portrait, 85mm, depth of field, film grain
negatives: bad anatomy, bad hands, watermark, low quality, deformed,
           blurry, plastic, cgi, nude
```

## Stability / SDXL official prompting docs

**Not obtained as primary sources in this session.** Browser/`WebFetch`/`WebSearch` tools were unavailable to this agent; no Stability AI prompting page was retrieved or cited. There is **no** verified official Stability “tag lexicon” for camera / subject / act / quality / negatives comparable to Danbooru or the Civitai galleries above. Community CRXL usage is the evidence for SDXL NL dialect here.

Author-adjacent Civitai guidance (not Stability): [Pony Prompting: Master Guide](https://civitai.com/articles/31052), [What is score_9…](https://civitai.com/articles/4248) — structure + score chain, not a camera taxonomy.

## Practical takeaways for the pipeline

1. **Split dialects in PromptRecipe** (or family adapters): Pony score+`1girl` vs SDXL `photograph`+`woman`.
2. **Camera part is underused locally vs community** — high-reaction prompts routinely carry `looking at viewer` / `cowboy shot` / `depth of field` / `85mm`; eye-level language is almost unused.
3. **Act stays small:** standing/sitting + smile + optional looking/holding; framing stays in camera.
4. **SFW ≠ different quality dialect on Pony** — same score chain; subject clothing + NEG nude is the SFW lock.
5. **Frequency ≠ proof** — still ablate on Triad; especially distrust CRXL v9 X template spikes and Ultra author-board repeats.

## Raw analysis artifacts

Working JSON archived 2026-11-30 under [`research-caches/civitai_lexicon/`](../../../../archive/retired_2026-11-28_pre-krea2/research-caches/civitai_lexicon/) (`*_none.json`, `*_soft.json`, `*_x.json`, `analysis_summary.json`, `pooled_keepers.json`). Disposable; this Markdown is the keeper note.
