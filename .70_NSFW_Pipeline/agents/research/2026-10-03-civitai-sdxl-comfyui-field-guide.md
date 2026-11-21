# Civitai / SDXL / ComfyUI field guide (Gemini notebook dump)

**Date:** 2026-10-03  
**Trust:** provisional — community + Gemini synthesis, not primary-source verified end-to-end  
**Raw dump:** `D:\.000_AI\_per_Gemini\10-3-26`  
**Notebook:** [CUI — Civitai, SDXL & ComfyUI Field Guide](https://gemini.google.com/notebook/af94ff59-3543-4527-8ac1-ca6b27e708f5)  
**Related:** [`2026-10-03-prompt-token-economy-and-focus.md`](2026-10-03-prompt-token-economy-and-focus.md), [`2026-10-03-character-consistency-local.md`](2026-10-03-character-consistency-local.md), April [`NSFW_REALISM_BEST_PRACTICES_2026-04-23.md`](NSFW_REALISM_BEST_PRACTICES_2026-04-23.md)

## Question

What community / Stability-adjacent SOP does the 2026 Gemini field guide claim for SDXL resolution, sampler lineage, prompt syntax, LoRA stacking, and refinement nodes — and what should Matrix Seeding adopt vs hold for a verify pass?

## Findings (from dump; verify before promoting)

### 1) Resolution bucketing (~1,048,576 px)

SDXL trained on discrete aspect buckets; off-bucket sizes are blamed for limb/face duplication and composition warp.

| Use | Size |
|---|---|
| Square / screening | `1024 × 1024` |
| Standard character cards | `896 × 1152` (3:4 / 4:5) |
| Full-body vertical | `832 × 1216` (2:3) |
| Mobile 9:16 | `768 × 1344` or `704 × 1408` |
| Landscape | `1216 × 832` / `1344 × 768` / `1536 × 640` |

ComfyUI note in dump: pair `CLIPTextEncodeSDXL` target width/height with the empty latent so scale conditioning matches resolution.

**Local lock today:** Matrix eth matrices use **`832 × 1216`** — already on the full-body vertical bucket. No change required for eth L0; consider `896 × 1152` only if we add a “portrait card” lane.

### 2) Sampler / scheduler by lineage

| Lineage | Sampler + scheduler | Steps | CFG | Other |
|---|---|---|---|---|
| Base SDXL / photoreal (BSY Ultra, Juggernaut, RealVis) | `dpmpp_2m` + `karras` | 25–35 | 5.0–7.0 | Creative: `dpmpp_2m_sde` / `euler_ancestral` + karras, CFG 4.5–6.0 |
| Pony Diffusion V6 | `euler_ancestral` or `dpmpp_2m` + `karras` | 24–30 | 6.5–7.5 | **Clip Skip 2** (`CLIPSetLastLayer: -2`) mandatory |
| SDXL Lightning | `euler` / `euler_ancestral` + `sgm_uniform` | 4–8 | 1.0–2.0 | Higher CFG burns contrast |
| SDXL Turbo | `dpmpp_2m` / `euler_ancestral` + karras/normal | 1–4 | 1.0–2.5 | — |

**Local lock today:** BSY eth matrices = `dpmpp_2m` / `karras` / 30 / CFG 6 — inside the photoreal band. Do not import Pony clip-skip or score tags onto BSY.

### 3) Prompt syntax stays lineage-locked

Cross-applying syntax pollutes CLIP self-attention (dump claim; aligns with our thin-recipe work).

- **Natural-language SDXL (BSY):** caption prose, camera/lens (`shot on 50mm`, `raw photo`), **minimal** NEG (`(plastic skin:1.3), low quality, blur`), Clip Skip 1.
- **Pony V6:** aesthetic rank prefix (`score_9` … `score_4_up`) + tags, Clip Skip 2, minimal NEG.
- **Illustrious:** Danbooru tags + NL blend, Clip Skip 2, CFG 5–7, `euler_a` or `dpmpp_2m` karras.

Reinforces eth strip lesson: thin POS skin locks > NEG encyclopedia; keep Hub/Manual BSY recipes NL, not Pony score soup.

### 4) Safe LoRA weight bands

| Role | Weight | Notes |
|---|---|---|
| Character | 0.70–0.90 | Drop to 0.65–0.75 when stacked with style |
| Action / interaction | 0.40–0.65 | **Never exceed 0.70** (geometry melt vs base UNet) |
| Style / texture | 0.30–0.60 | — |

Chain: Character @ ~0.75 → Act @ ~0.50 → Texture @ ~0.40 → KSampler.

**Local policy:** Character LoRA remains **v3 lane** (`char_lora_act_hold`); do not stack into eth_strip until thin ladder closes. When that lane opens, start Character ≤0.75 and Act ≤0.65.

### 5) Enhancement nodes (later ops, not eth L0)

- **FreeU v2 (SDXL presets):** `b1` 1.10–1.30, `b2` 1.20–1.40, `s1` 0.60–0.90, `s2` 0.20–0.40. High `b*` → crushed shadows / contrast halos.
- **FaceDetailer (Impact Pack):** full-body `832×1216` faces are tiny latent patches; SOP = base sample → VAE decode → FaceDetailer (`face_yolov8m.pt`) denoise **0.30–0.45** with locked character prompt tags.

Neither is on the Art whitelist / eth matrix path today — park for a refinement matrix after prompt locks stabilize.

## Adopt vs hold

| Claim | Action |
|---|---|
| `832×1216` + `dpmpp_2m/karras` @ CFG 5–7 for BSY | **Keep** (already locked) |
| Lineage-separate prompt syntax | **Keep / enforce** in recipes |
| Minimal NEG on NL SDXL | **Align** with ultrathin strip (prefer POS skin phrase) |
| Character LoRA 0.7–0.9 / Act ≤0.65 | **Hold for v3** Char LoRA lane |
| FreeU / FaceDetailer SOP | **Hold** — separate verify matrix |
| `CLIPTextEncodeSDXL` size match | Spot-check harness graphs when touching SDXL encode path |

## Source hygiene

- Dump is a **synthesis** (Stability specs + ComfyUI guidelines + Civitai community). Prefer primary docs (SDXL paper/card, ComfyUI node docs) when promoting to `library/findings.jsonl`.
- Do not treat Gemini notebook text as SoT over local graded matrices (`eth_bare_baseline`, `eth_bare_ultrathin`).
