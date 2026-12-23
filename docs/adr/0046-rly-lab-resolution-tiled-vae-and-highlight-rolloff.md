# ADR 0046: Confined RLY lab lane — native resolution, tiled VAE, and highlight roll-off

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User + Agent
- **Implementation:** Planned (lab manifest committed; `RLY_Character_Still.json` stays `832x1216` until graded A/B)
- **Builds on:** `docs/adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md`, `docs/adr/0044-rly-author-corpus-embedded-metadata-and-workflow-diff.md`

## Context

In our 2026-12-23 **`max_edge = 1024px` resolution-normalized** CPU benchmark across all `978` local author/community stills and `300+` studio renders:

- **Author-Verified (`n=588`, `2.52 MP` native):** `lap@1024 = 393.4`, highlight clip (`>=250`) = **`0.05%`**.
- **Community non-SO (`n=245`, `2.49–2.55 MP` native):** `lap@1024 = 415.5–455.4`, highlight clip = **`0.00–0.01%`**.
- **Community `SO Bea` (`n=31`, `9.46 MP` via `1.5× bilinear`):** `lap@1024 = 165.6` (**`2.4×` softer** than Author-Verified!).
- **Our Studio (`R1`/`R2`/`Side-Series`, `1.01 MP` `832×1216`):** `lap@1024 = 112.4–148.6` (`rly_phoenix_ckpts` = `59.2`), highlight clip = **`1.89–2.73%`** (~40× higher blown-out plastic highlights).

## Decision

1. Isolate **native resolution + `VAEDecodeTiled` (`tile_size=512`, `overlap=64`)** on `EmptySD3LatentImage` (never `EmptyLatentImage`) across **3 confined lab arms** (`docs/rly/lab_krea2_author_ab/lab_manifest.json`):
   - `R0_1mp`: `832×1216` (`1.01 MP`, current studio control)
   - `R1_18mp`: `1152×1536` (`1.77 MP`, `3:4` portrait)
   - `R2_25mp`: `1352×1824` (`2.47 MP`, matching Author-Verified `2.52 MP` median)
2. **Explicitly exclude `1.5× bilinear` upscaling to `9.46 MP`** from the primary lab lane (`lap@1024 = 165.6` proved bilinear softening destroys micro-detail).
3. Record wall-clock `s/img`, peak VRAM, `lap@1024`, `spec>=250 %` (target `<0.2%`), `noise_proxy`, and ArcFace cosine before considering any production default change.

## Validation

- `docs/rly/lab_krea2_author_ab/lab_manifest.json`
- `python scripts/audit_adrs.py --strict`
