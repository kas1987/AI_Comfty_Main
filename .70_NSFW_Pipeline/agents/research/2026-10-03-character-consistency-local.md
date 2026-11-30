# Character consistency across sweeps — local operating model

**Date:** 2026-10-03  
**Primary-source companion:** [`2026-10-03-character-consistency-across-sweeps.md`](2026-10-03-character-consistency-across-sweeps.md)  
**Field guide (LoRA bands / res buckets):** [`2026-10-03-civitai-sdxl-comfyui-field-guide.md`](2026-10-03-civitai-sdxl-comfyui-field-guide.md)  
**Eth keyword classes (nationality > skin; no mix words):** [`2026-10-03-ethnicity-prompt-keywords-community.md`](2026-10-03-ethnicity-prompt-keywords-community.md)  
**Matrices:** `D:\.000_AI\.75_Manual_Analysis\matrices/eth_strip_focus/`, `eth_bare_baseline/`, `eth_bare_ultrathin/`

## Question

Why does “the same character” drift when we change ethnicity cards, acts, or seeds — and what levers exist before training a Character LoRA?

## Levers (strongest → weakest for *named* identity)

| Lever | What it holds | What it does not |
|---|---|---|
| **Character LoRA / DreamBooth** | Face/body identity of one trained subject across many prompts | Free eth *axis* (LoRA fights the eth card); needs its own matrix lane |
| **Reference adapters** (IP-Adapter / InstantID — custom nodes) | Likeness from a ref image | Not on Art whitelist today; separate profile if ever used |
| **Thin physical prompt lock** | Ethnicity *family* (skin/hair/eyes + national anchor) + opposite NEG | A specific person’s face; loses to strong act/aesthetic priors |
| **Fixed seed** | Reproducible *composition* for one prompt | New prompt ⇒ often new face; seed ≠ identity |
| **Fat prompt / many weights** | Noise | Often *hurts* eth lock (token competition) |

Local evidence already says identity is easiest on facial/cowgirl/missionary and hardest on DAP/spit fails; glam/makeup packages homogenize eth ([`nsfw_ethnicity_prompt_guidance.json`](../../../../archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/nsfw_ethnicity_prompt_guidance.json)). Persona *identity* SoT remains Atlas (`AGENTS.md`) — generation tags are not faces.

## Why ethnicity “fights back”

1. **Axis = subject rewrite** — each eth card is a different person family by design; that is not “one character failing,” it is the matrix working.  
2. **Act / scene priors** — beach, kneeling, porn-aesthetic tan lines (BSY) overwrite subtle face locks.  
3. **Token soup** — quality + dual skin + hips + four breast weights crowd CLIP’s ~75-token window.  
4. **Seed change** — new noise schedule path; treat seed grids as *variance probes*, not identity anchors.

## Protocol for `eth_strip_focus`

- **v1 (now):** prompt-lock only — thin cards, fixed seed `42100`, phases L0→L1. Grade eth family, not “same woman as run 109.”  
- **v2 (later):** one winning thin card × `seed_mode=grid` — measure how much face moves.  
- **v3 (Character LoRA lane):** pick *one* persona; train or load Character LoRA; lock LoRA + checkpoint; vary **act/camera only** (not eth subject pile). Separate matrix id, e.g. `char_lora_act_hold`. Start Character ~0.75 / Act ≤0.65 per field guide.

Do not put Character LoRA into eth_strip phases until the thin ladder finishes — otherwise you cannot tell prompt vs LoRA.

## Reproduce

```text
python scripts/run_focus_matrix.py --phases L0_eth L1_pendulous
python scripts/run_focus_matrix.py --phases L0_eth --queue --wait --export-pack
```
