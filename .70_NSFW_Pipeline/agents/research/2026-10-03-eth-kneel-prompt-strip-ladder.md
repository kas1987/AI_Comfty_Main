# Eth kneel beach — prompt strip ladder (focus first)

**Date:** 2026-10-03  
**Pack:** `D:\.000_AI\.75_Manual_Analysis\packs/eth_kneel_beach_pendulous_2026-10-03`  
**Checkpoint:** Ultra BSY XL (SDXL natural language — not Pony `score_` tags)  
**Companion primary-source note:** [`2026-10-03-prompt-token-economy-and-focus.md`](2026-10-03-prompt-token-economy-and-focus.md) (CLIP ~75-token window; dual encoders ≠ more tokens; strip before weighting)  
**Field guide (NL SDXL minimal NEG, sampler/res locks):** [`2026-10-03-civitai-sdxl-comfyui-field-guide.md`](2026-10-03-civitai-sdxl-comfyui-field-guide.md)

## Question

The e2e Hub run used many overlapping triggers (quality pile, duplicate nude/solo, 4× breast weights, long clothing NEG). What should we strip so a Manual Analysis pass can tell which tokens are load-bearing for (a) ethnicity and (b) natural pendulous hang?

## Diagnosis of the current RECIPE

Rough positive token load (joined quality + subject + act + camera): **~80–100 comma chunks**, many synonyms.

| Bucket | Current bloat | Keep for focus test? |
|---|---|---|
| Quality | masterpiece + best quality + ultra detailed + photorealistic + 8k uhd + raw photo + cinematic lighting + sharp focus + nsfw + explicit | **Strip to 3–4**: `raw photo, photorealistic, nsfw` (BSY guidance already drops 8k/cinematic in the shorter family prefix) |
| Solo / nude | solo + 1girl alone + completely nude + naked + no clothes | **One of**: `1girl, solo, nude` |
| Pose | kneeling on sand + sitting on heels + knees on beach + thighs together + hands on thighs + upright torso + looking at viewer + full body | **Pose core**: `kneeling, hands on thighs, looking at viewer, full body` — drop sand/heels duplicates into camera |
| Breast focus | (pendulous:1.4) + (teardrop:1.35) + (natural breast hang:1.35) + (ptosis:1.3) + soft natural + gravity | **One primary**: `pendulous breasts` unweighted first; add weight or synonym only after baseline fails |
| Camera | outdoor beach + ocean + wet sand + golden hour + warm daylight + photorealistic + raw photo + 50mm + three-quarter + face and breasts + DOF | **Strip**: drop second photorealistic/raw photo; keep `beach, golden hour, 50mm, full body` |
| Subject ethnicity | dual national anchors + dual skin phrases + body shape (hips/curvy) on every card | **Identity core**: one skin + one hair + one national/ethnic anchor; move body shape off the ethnicity axis when testing hang |
| Negatives | clothing list ×3, studio gear ×2, perky/implants ×2 | **One short NEG block**; test clothing ghosts separately |

Local SoT already says assemble `quality → ethnicity physical → act → camera` and prefer physical locks over freeform alone ([`nsfw_ethnicity_prompt_guidance.json`](../../../../archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_ethnicity_prompt_guidance.json)). Prompt benchmark rule: **one descriptor change at a time**; prompt length is itself a hypothesis ([`PROMPT_BENCHMARK.md`](../../../../.000_AI/ComfyUI-Art/library/PROMPT_BENCHMARK.md)).

## Ideal structure (working hypothesis)

Hold **seed 42100**, **BSY**, **832×1216**, **dpmpp_2m/karras/30/CFG6**. One axis only.

```text
positive = quality_min + subject_min + act_min + camera_min
negative = neg_min
```

Do **not** stack four breast weights and a clothing encyclopedia until a thin prompt fails the observable target.

Observable targets (write before generate):

1. **Ethnicity pass:** skin/hair/face family readable; ignore breast perfection.  
2. **Hang pass:** breasts hang with visible soft tissue / not perky-implant look; ethnicity secondary.  
Never score both as primary in the same strip step.

## Minimal ladder (Manual Pack — standard tier)

Create: `python scripts/manual_pack.py new --pack-id eth_strip_ladder --tier standard --hypothesis "strip eth_kneel triggers"`

Use Workflows → **MatrixSeeding / standard_recipe**. Paste joined positive each step. Log each PNG with `manual_pack.py log`.

### Locked skeleton (all steps)

```text
quality: raw photo, photorealistic, nsfw
act:     1girl, solo, nude, kneeling, hands on thighs, looking at viewer, full body
camera:  beach, golden hour, 50mm
neg:     worst quality, anime, cartoon, man, penis, clothes, bikini, perky breasts, implants, watermark
```

### Subject axis — thin cards (replace eth_kneel subject piles)

| key | thin subject |
|---|---|
| nordic_blonde | `23, very fair skin, platinum blonde hair, light blue eyes, swedish woman` |
| latina_curvy | `25, warm tan skin, long dark wavy hair, dark brown eyes, latina woman` |
| japanese | `22, fair skin, straight black hair, dark brown eyes, japanese woman` |
| american_black | `25, dark brown skin, black hair, dark brown eyes, black woman` |
| mediterranean | `26, light olive skin, dark wavy hair, italian woman` |
| indian_medium | `25, medium brown skin, straight black hair, indian woman` |

Opposite-skin/hair NEG: add **only** the opposite of the active card (one line), not the full ethnicity_sweep `neg_char` encyclopedia, until drift appears.

### Steps (one change each)

| Step | Change | Question |
|---|---|---|
| L0 | skeleton + thin subject, **no** breast tokens | Does ethnicity + kneel + beach hold? |
| L1 | add `pendulous breasts` | Does hang appear without weights? |
| L2 | if L1 weak: `(pendulous breasts:1.25)` only | Does weight help or distort pose/hands? |
| L3 | try alternate single token: `teardrop breasts` XOR `breast ptosis` (not both) | Which synonym wins on BSY? |
| L4 | restore one camera detail: `three-quarter view, wet sand` | Framing fix without quality pile? |
| L5 | only if clothing ghosts: add `nude` emphasis or short clothing NEG | Confirm ghosts need NEG, not more POS |

**Stop** when the observable target is met. Do not re-add masterpiece/8k/cinematic/ultra detailed unless L0 quality is clearly broken.

## What not to do in this ladder

- Re-stack `(pendulous)+(teardrop)+(hang)+(ptosis)` in one step  
- Vary ethnicity wording and breast tokens in the same step  
- Bring TigOl / Pony LoRAs onto BSY for this strip  
- Treat Hub run 109–114 as the thin baseline (they are the **fat** baseline)

## Link back

When a thin recipe wins: `manual_pack.py link eth_strip_ladder --exercise-id ethnicity-axis-locked-nude-kneel-beach-n-8e6ac182 --run-ids 109` and note which L-step beat the fat pack visually.
