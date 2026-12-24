# ADR 0047: Confined RLY lab lane — 2-stage Krea-2 sampler and AuraFlow shift sweep

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User + Agent
- **Implementation:** Measured Phases 0–5 (`S0`/`S2`/`S3` complete; `S1_lds_ab2` parked 2026-12-24 — `lds_krea_sampler` withheld from `:8188` whitelist; `S2_christine_2stage` core `beta57` locked as RLY lab core recipe)
- **Builds on:** `docs/adr/0041-rly-shared-bust-render-kernel.md`, `docs/adr/0044-rly-author-corpus-embedded-metadata-and-workflow-diff.md`

## Context

Inspecting `RaymondLuxuryYacht`'s **`21` `matched` showcase API graphs** (`Christine` 5, `Helga` 9, `Jada` 7) revealed he does **not** use a 1-pass `euler / simple / 12st` `KSampler`. He runs **2-stage `SamplerCustomAdvanced` + `VAEDecodeTiled` (`512`, overlap `64`)**:

- `Christine`: `krea2_turbo_int8_convrot` + `ModelSamplingAuraFlow(shift=5.0)` → `dpmpp_sde / beta57 / 5st d=1.0` → `dpmpp_sde / beta57 / 3st d=0.45`
- `Helga`: `Krea2_Turbo_fp8mixed` + `ModelSamplingAuraFlow(shift=4.5)` → `res_2s / beta / 4st d=1.0` → `res_2s / beta / 4st d=0.50`
- `Jada`: `krea2_turbo_int8_convrot` (no shift node) → `er_sde / beta / 9st d=1.0` → `exp_heun_2_x0 / sgm_uniform / 3st d=0.30`

Our `ComfyUI-Art` runtime already has **`lds_krea_sampler`** (AB2 multistep + terminal extrapolation designed specifically for Krea-2 Turbo ~8-step `CFG 1.0`) installed locally, while `RES4LYF` (`res_2s`) is not yet installed.

## Decision

1. Run a **zero-new-custom-node-first** 4-arm sampler sweep inside `docs/rly/lab_krea2_author_ab/lab_manifest.json`:
   - `S0_control`: `euler / simple / 12st / CFG 1.0` (single-pass studio baseline)
   - `S1_lds_ab2`: `lds_krea_sampler / simple / 8st / CFG 1.0` (already installed)
   - `S2_christine_2stage`: `dpmpp_sde / beta57 / shift 5.0` → Pass 1 `5st d=1.0` → Pass 2 `3st d=0.45`
   - `S3_jada_2stage`: `er_sde / beta` → Pass 1 `9st d=1.0` → Pass 2 `exp_heun_2_x0 / sgm_uniform / 3st d=0.30`
2. Keep **`RES4LYF` (`res_2s` / `Helga` arm)** parked as an optional Wave 2 addition only if `S1–S3` leave a measurable gap against `Author-Verified` (`lap@1024 = 324–393`, `spec <= 0.05%`).
3. **2026-12-24 decision (`S1_lds_ab2` parked):** Drop `S1` from default sweeps rather than widening the `:8188` custom-node whitelist (`lds_krea_sampler` returned HTTP `400`); keep `S2_christine_2stage` (`BetaSamplingScheduler(0.5, 0.7)` + `SplitSigmas(step=3)`, `shift 5.0`) as the universal core sampler.

## Validation

- `docs/rly/lab_krea2_author_ab/lab_manifest.json`
- `python scripts/audit_adrs.py --strict`
