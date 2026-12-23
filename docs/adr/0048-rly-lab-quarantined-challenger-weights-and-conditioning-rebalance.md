# ADR 0048: Confined RLY lab lane — quarantined challenger weights and conditioning rebalance

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User + Agent
- **Implementation:** Done for weight staging (4/4 SHA-256 verified & published 2026-12-23; `huwhitememes/comfyui-krea2-conditioning` Security GO / Integration CONDITIONAL GO pending 8-cell matrix; `MODEL_HOSTS.md` default routing unchanged)
- **Builds on:** `docs/adr/0007-weight-download-integrity-boundary.md`, `docs/adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md`

## Context

Official Civitai API stats and exact SHA-256 hashes matched from our `rly_author_corpus.db` identified **4 missing exploratory Krea-2 weights** (~`38.52 GB` total vs `1,130 GB` free on `D:`):

1. `realism_engine_krea2_v3.1.safetensors` (`1.46 GB`, Civitai `3109006`, `67,922` dl, `a6712629445a...`) — exact match to `Bea/33.jpg` & community stack (we currently have `v2.0` / `3070702`).
2. `SICK_OLLIE_Krea2-int8_convrot.safetensors` (`12.25 GB`, Civitai `3154408`, `23,926` dl, `9.4%` up/dl, `afde753b7f8b...`) — exact match to `Bea/33.jpg`.
3. `krea2_turbo_fp8_scaled.safetensors` (`12.24 GB`, Civitai `3072332`, `32,501` dl, `9.5%` up/dl, `eb4dd8c612cf...`) — exact match to `Carla/20.jpg` (`krea2Turbo_v10_2951489`).
4. `krea2_turbo_int8_convrot.safetensors` (`12.57 GB`, Civitai `3091481`, `23,602` dl, `7.0%` up/dl, `8e4eeda70dd5...`) — exact match to `Christine`/`Jada` Official Comfy-Org INT8.

Separately, the `31` `SO*` community PNGs use `ConditioningKrea2Rebalance`. Community reports flag raw un-renormalized multipliers as unstable, while `huwhitememes/comfyui-krea2-conditioning` adds RMS renormalization.

## Decision

1. **Download and SHA-256-verify all 4 lab weights before publication** per ADR `0007` (write to `.part`, verify exact 64-char SHA-256 from Civitai API, then atomically rename into the git-ignored `Models/` shelf — never touching or deleting existing weights, and **never** printing tokens from `HuggingFace/civitai.token`).
2. **Quarantine routing:** Do **not** change `MODEL_HOSTS.md` live defaults or production workflows until a graded lab matrix (using `scripts/rly_identity_eval.py` + `scripts/rly_xy_matrix.py` + true `strength=0.0` base) beats `CyberRealistic V4 INT8` / `Lomo v50 FP8` / `Lustify v10 FP8`.
3. **Conditioning Rebalance evaluation (inspect before installing):** Clone `huwhitememes/comfyui-krea2-conditioning` into an isolated inspection path (outside `ComfyUI-Art/custom_nodes` allowlist initially) for security/code review before adding to Art. Never test un-renormalized multipliers.

## Validation

- `docs/rly/lab_krea2_author_ab/lab_manifest.json`
- SHA-256 verification receipt written beside manifest / session scratch (zero secrets logged)
- `python scripts/audit_adrs.py --strict`
