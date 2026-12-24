# ADR 0051: Empirical bench results and continuous evidence loop

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User + Agent
- **Implementation:** Measured Phases 0–5 on RTX 4070 Ada (`60` `rly.lab_eval.v1` rows); `scripts/rly_lab_bench.py` landed; hardening wave P1–P7 + Stage 6 fixes landed; `MODEL_HOSTS.md` 2026-12-23 RLY host role lock recorded (`CyberReal_V4` fast INT8, `Lomo_ReDef` glam FP8, `Lustify_v1` stylized/white-wall reserve); UI workflow `RLY_Character_Still.json` migrated to `CyberReal_V4` + `S2` + Realism `0.6`
- **Builds on:** `docs/adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md`, `docs/adr/0045-rly-lab-prompt-density-secondary-triggers-and-headroom.md`, `docs/adr/0046-rly-lab-resolution-tiled-vae-and-highlight-rolloff.md`, `docs/adr/0047-rly-lab-two-stage-krea2-sampler-and-shift-sweep.md`, `docs/adr/0048-rly-lab-quarantined-challenger-weights-and-conditioning-rebalance.md`, `docs/adr/0049-rly-lab-readiness-evaluator-and-xy-hardening.md`, `docs/adr/0050-rly-lab-beta57-multi-lora-and-xy-glue.md`

## Context

On 2026-12-23 the confined RLY Krea-2 lab ran seven GPU smoke/screen/confirm/probe phases on an RTX 4070 Ada against live `:8188`. Each phase wrote a `stills_manifest.json` (`rly.lab_stills.v1`) and a matching `rly.lab_eval.v1` JSONL produced by `scripts/rly_lab_readiness.py` (`max_edge=1024`, `spec_threshold=250`) plus ArcFace fields from `scripts/rly_identity_eval.py`. Every JSONL row in this snapshot has `cos_base=null` and `mae_base=null`.

Exact JSONL counts (joined 1:1 to stills manifests by `still_path`):

| Phase | JSONL rows | Manifest stills | Sum of `elapsed_s` |
|---|---:|---:|---:|
| Phase 0 smoke | 6 | 6 | 162.72 |
| Phase 1 smoke | 10 | 10 | 436.71 |
| Phase 2 smoke | 4 | 4 | 132.35 |
| Phase 3a screen | 15 | 15 | 361.09 |
| Phase 3b confirm | 6 | 6 | 224.47 |
| Phase 4 Author 04 probe | 7 | 7 | 232.97 |
| Phase 5 dry host rematch | 12 | 12 | 393.37 |
| **Total** | **60** | **60** | **1943.68** |

`6+10+4+15+6+7+12 = 60`. All `60` stills routed to `.102` `human_queue`. Phase 2 planned `S1_lds_ab2` (`LDSKrea2PresetSampler`) and skipped it: the live headless daemon `--whitelist-custom-nodes` list does not include that class (`HTTP 400`). `scripts/comfyui/profiles.py` withholds pack `lds_krea_sampler` from the Art launch profile.

CPU challenge protocol for later waves: `D:\.000_Studio_Brain\00-Inbox\2026-12-23-grok-review-and-cpu-challenge-protocol.md` (`rly.grok_cpu_audit.v1`). Proposed patches `P1`–`P7` are a hardening wave in progress; this record does not claim those patches have landed or that their tests ran.

Two sharpness/noise pipelines exist on this machine and must stay in separate tables:

1. **Lab JSONL method (this ADR):** `scripts/rly_lab_readiness.py` resizes the long edge to `1024` with PIL `LANCZOS`, then `lap1024` = OpenCV Laplacian variance and `noise_proxy` = residual std after `GaussianBlur` (`sigma=1.0`).
2. **Earlier author/community/studio corpus method (ADR `0046` context):** long-edge `1024` via OpenCV `INTER_AREA` downscale / `INTER_CUBIC` upscale, with a 3×3 median-blur residual noise proxy. ADR `0046` cites Author-Verified `lap@1024 = 393.4` from that corpus method.

Repeatability now lives in `docs/rly/BENCH_METHODOLOGY.md` and the 1-command runner `scripts/rly_lab_bench.py`. Canonical CPU dry-run:

`D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe scripts\rly_lab_bench.py --plan PLAN.json --out-dir OUT --dry-run`

Live mode checks `/queue` idle, the Chromatic Router mutex holder (`idle` or `comfy`), and `/object_info` for every required node class before the first render. The runner still leaves `cos_base` / `mae_base` null; wiring those from the matched `strength=0.0` still is a noted future follow-up. The expanded pipeline remains `docs/rly/lab_krea2_author_ab/lab_manifest.json`, `scripts/rly_lab_workflow.py`, `scripts/rly_lab_readiness.py`, `scripts/rly_identity_eval.py`, and `scripts/rly_xy_matrix.py`.

## Measured Evidence (Phases 0–5)

All `lap1024` / `spec_clip_pct` / `noise_proxy` values below are the **LANCZOS + Gaussian** lab JSONL method. Do not place ADR `0046` corpus `lap@1024` figures in these tables.

Host `Lomo_v5` is `gonzaLomoKrea2_v50_fp8`. Seeds are `104100` (`A`) and `104101` (`B`). Character LoRA tag `lA1p0` is strength `1.0`; `base` is strength `0.0`.

### Phase 0 — control, true base, and first `S2` probe (`Lomo_v5`)

| Cell | Slug | Prompt | Sampler | Str | Seed | s | `cos_auth` | `cos_auth_max` | `lap1024` | `spec%` | `noise` |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `p0_phx_base_a` | phoenix | P0 | S0 | 0.0 | 104100 | 27.25 | 0.4565 | 0.4106 | 208.3 | 1.0725 | 3.82 |
| `p0_phx_1p0_a` | phoenix | P0 | S0 | 1.0 | 104100 | 28.55 | 0.6698 | 0.6225 | 243.7 | 0.9030 | 4.25 |
| `p0_phx_1p0_b` | phoenix | P0 | S0 | 1.0 | 104101 | 24.06 | 0.6637 | 0.6215 | 287.5 | 0.0001 | 4.59 |
| `p0_asp_base_a` | aspen | P1 | S0 | 0.0 | 104100 | 24.11 | 0.3219 | 0.3352 | 190.9 | 0.0000 | 3.62 |
| `p0_asp_1p0_a` | aspen | P1 | S0 | 1.0 | 104100 | 25.69 | 0.8137 | 0.7219 | 147.7 | 0.0000 | 3.17 |
| `p0_phx_s2_beta57` | phoenix | P0 | S2 | 1.0 | 104100 | 33.06 | 0.6689 | 0.6731 | 262.5 | 0.0000 | 4.25 |

Phoenix P0 `strength=1.0` two-seed average: `cos_auth=0.6667`, `lap1024=265.6`. True `strength=0.0` Phoenix base `cos_auth=0.4565` is the matched identity floor for later LoRA deltas.

### Phase 1 — prompt density and resolution (`Lomo_v5`, `S0`, `strength=1.0`)

| Cell | Slug | Prompt | Res | Seed | s | `cos_auth` | `cos_auth_max` | `lap1024` | `spec%` | `noise` |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `p1_phx_P1_R0_a` | phoenix | P1 | R0 | 104100 | 27.14 | 0.7227 | 0.6443 | 238.2 | 0.0000 | 4.07 |
| `p1_phx_P1_R0_b` | phoenix | P1 | R0 | 104101 | 24.06 | 0.7307 | 0.6876 | 231.8 | 0.0001 | 4.00 |
| `p1_phx_P2_R0_a` | phoenix | P2 | R0 | 104100 | 25.69 | 0.7245 | 0.6658 | 328.8 | 0.0001 | 4.47 |
| `p1_phx_P2_R0_b` | phoenix | P2 | R0 | 104101 | 24.33 | 0.7581 | 0.7436 | 401.7 | 0.0006 | 5.13 |
| `p1_phx_P2_R1_a` | phoenix | P2 | R1 | 104100 | 43.58 | 0.7225 | 0.7051 | 368.6 | 0.0000 | 4.86 |
| `p1_phx_P2_R1_b` | phoenix | P2 | R1 | 104101 | 43.62 | 0.7437 | 0.7054 | 317.1 | 0.0019 | 4.47 |
| `p1_phx_P2_R2_a` | phoenix | P2 | R2 | 104100 | 61.66 | 0.7210 | 0.6856 | 442.2 | 0.0004 | 5.49 |
| `p1_phx_P2_R2_b` | phoenix | P2 | R2 | 104101 | 61.70 | 0.7260 | 0.6392 | 300.8 | 0.0000 | 4.49 |
| `p1_phx_P0_R2_a` | phoenix | P0 | R2 | 104100 | 61.69 | 0.7241 | 0.6766 | 251.0 | 0.0012 | 4.28 |
| `p1_asp_winner_a` | aspen | P2 | R2 | 104100 | 63.24 | 0.7813 | 0.6805 | 483.9 | 0.8254 | 6.03 |

Phoenix two-seed averages:

| Arm | n | avg `cos_auth` | avg `lap1024` | avg `spec%` | avg s |
|---|---:|---:|---:|---:|---:|
| P1 × R0 | 2 | 0.7267 | 235.0 | 0.0001 | 25.60 |
| P2 × R0 | 2 | 0.7413 | 365.3 | 0.0003 | 25.01 |
| P2 × R1 | 2 | 0.7331 | 342.8 | 0.0010 | 43.60 |
| P2 × R2 | 2 | 0.7235 | 371.5 | 0.0002 | 61.68 |

Phase 0 Phoenix P0 × R0 `strength=1.0` average `cos_auth=0.6667` → Phase 1 P1 × R0 `0.7267` (`+0.0600`). P2 × R0 average `lap1024=365.3` vs P1 `235.0`. P2 × R0 (`~25s`) matched P2 × R2 (`~62s`) on identity (`0.7413` vs `0.7235`) while R2 kept a slightly higher average Laplacian (`371.5` vs `365.3`). The Phase 1 runner wrote `winner_phoenix = {P2_author_prose_sanitized, R2_25mp}`; later phases reused the faster `P2 × R0` cell. Aspen P2 × R2 `spec_clip_pct=0.8254` exceeded the lab `0.2` gate.

### Phase 2 — sampler sweep (`Lomo_v5`, `P2 × R0`, `strength=1.0`; `S0` reused from Phase 1)

| Sampler | Seed | s | `cos_auth` | `cos_auth_max` | `lap1024` | `spec%` | `noise` |
|---|---:|---:|---:|---:|---:|---:|---:|
| S0 (Phase 1 reuse) | 104100 | 25.69 | 0.7245 | 0.6658 | 328.8 | 0.0001 | 4.47 |
| S0 (Phase 1 reuse) | 104101 | 24.33 | 0.7581 | 0.7436 | 401.7 | 0.0006 | 5.13 |
| S2 | 104100 | 34.58 | 0.7401 | 0.6816 | 275.0 | 0.0001 | 4.32 |
| S2 | 104101 | 39.08 | 0.8030 | 0.7711 | 257.7 | 0.0000 | 4.15 |
| S3 | 104100 | 28.61 | 0.7135 | 0.6801 | 289.7 | 0.0001 | 4.43 |
| S3 | 104101 | 30.08 | 0.7610 | 0.7203 | 296.6 | 0.0000 | 4.47 |

Two-seed averages: `S0` `cos_auth=0.7413` / `lap1024=365.3` / `25.01s`; `S2` `0.7716` / `266.3` / `36.83s` (peak Phoenix `cos_auth=0.8030`); `S3` `0.7373` / `293.1` / `29.34s`. `S1` was not rendered.

### Phase 3a — host screen (`P2 × R0 × S0`, seed `104100`, Phoenix)

Phase 3a JSONL has no `Lomo_v5` `strength=1.0` solo row. The ranking below reuses Phase 1 `p1_phx_P2_R0_a` for that incumbent cell (same host, prompt, resolution, sampler, seed, and strength).

| Host | Pool | base `cos` | 1.0 `cos` | LoRA Δ | 1.0 `cos_max` | 1.0 s | 1.0 `lap1024` | 1.0 `spec%` | 1.0 `noise` |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `Lustify_v1` | incumbent | 0.4262 | 0.8183 | +0.3920 | 0.7285 | 31.58 | 195.2 | 0.0000 | 3.51 |
| `Lomo_ReDef` | incumbent | 0.5874 | 0.7966 | +0.2091 | 0.7176 | 24.17 | 380.6 | 0.0000 | 4.58 |
| `CyberReal_V4` | incumbent | 0.5243 | 0.7903 | +0.2660 | 0.7366 | 19.61 | 173.8 | 0.0000 | 3.37 |
| `Turbo_fp8` | ADR 0048 | 0.3168 | 0.7451 | +0.4283 | 0.7056 | 27.06 | 164.0 | 0.0000 | 3.54 |
| `Turbo_int8` | ADR 0048 | 0.3278 | 0.7385 | +0.4107 | 0.7007 | 19.55 | 162.0 | 0.0000 | 3.54 |
| `SICK_OLLIE` | ADR 0048 | 0.4244 | 0.7334 | +0.3090 | 0.6750 | 19.56 | 173.6 | 0.0000 | 3.35 |
| `Lomo_v5` | incumbent | 0.5053 | 0.7245 | +0.2192 | 0.6658 | 25.69 | 328.8 | 0.0001 | 4.47 |

`Lomo_v5` Realism Engine v3.1 stack (Phase 3a, seed `104100`):

| Stack | s | `cos_auth` | `cos_auth_max` | `lap1024` | `spec%` | `noise` |
|---|---:|---:|---:|---:|---:|---:|
| base (`0.0` / `0.0`) | 25.56 | 0.5053 | 0.4903 | 284.0 | 0.0007 | 4.30 |
| Realism v3.1 `@ 0.6` solo | 27.05 | 0.5487 | 0.5492 | 291.7 | 0.0004 | 4.29 |
| Phoenix `@ 1.0` solo (Phase 1 reuse) | 25.69 | 0.7245 | 0.6658 | 328.8 | 0.0001 | 4.47 |
| Phoenix `@ 1.0` + Realism v3.1 `@ 0.6` | 28.59 | 0.7565 | 0.7036 | 380.7 | 0.0000 | 4.94 |

All 15 Phase 3a stills had `spec_clip_pct < 0.2`. Review routing marked `15/15` `human_required`. Incumbents `Lustify_v1`, `Lomo_ReDef`, and `CyberReal_V4` led Phoenix `strength=1.0` identity. ADR `0048` challengers stayed behind those three on this one-seed Phoenix screen.

### Phase 3b — stacked confirmation (`P2` + `R0` + `S2` core `beta57` + Realism v3.1 `@ 0.6`)

`CyberReal_V4`, `Lustify_v1`, and `Lomo_ReDef` × `{Phoenix s104101, Aspen s104100}`. Character LoRA `@ 1.0`, Realism v3.1 `@ 0.6`. Joined from Phase 3b `lab_eval.jsonl` + `stills_manifest.json`.

| Host | Slug | Seed | s | `cos_auth` | `cos_auth_max` | `lap1024` | `spec%` | `noise` |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `CyberReal_V4` | phoenix | 104101 | 27.17 | 0.7536 | 0.7100 | 430.0 | 0.0227 | 5.15 |
| `CyberReal_V4` | aspen | 104100 | 27.12 | 0.8158 | 0.7050 | 252.7 | 0.0166 | 4.30 |
| `Lustify_v1` | phoenix | 104101 | 40.62 | 0.8179 | 0.7421 | 207.3 | 0.0000 | 3.66 |
| `Lustify_v1` | aspen | 104100 | 39.33 | 0.7629 | 0.6888 | 306.1 | 0.0000 | 4.53 |
| `Lomo_ReDef` | phoenix | 104101 | 49.64 | 0.8192 | 0.7360 | 291.3 | 0.0000 | 4.27 |
| `Lomo_ReDef` | aspen | 104100 | 40.59 | 0.8042 | 0.7083 | 361.6 | 0.0003 | 4.99 |

2-anchor average `cos_auth`: `Lomo_ReDef 0.8117`, `Lustify_v1 0.7904`, `CyberReal_V4 0.7847`. Highlight clip on these six rows is `0.0000–0.0227%` (max `0.0227075160` on `CyberReal_V4` Phoenix), all under the lab `0.2` gate. Review routing marked `6/6` `human_required`. Production defaults stay locked until a human eye read confirms these rows.

### Phase 4 — Phoenix Author 04 magenta + chrome (`S2` `beta57`, seed `104101`)

Phoenix, `R0`, character LoRA `@ 1.0`. Six cells stack Realism v3.1 `@ 0.6`. `p4_Lomo_ReDef_clean_nore` is the matched Realism-off cell. Joined from Phase 4 `lab_eval.jsonl` + `stills_manifest.json`.

| Cell | Host | Prompt | RE | s | `cos_auth` | `cos_auth_max` | `lap1024` | `spec%` | `noise` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `p4_Lomo_ReDef_raw` | `Lomo_ReDef` | `A04_raw` | 0.6 | 35.36 | 0.7650 | 0.6802 | 1012.2 | 0.3810 | 8.71 |
| `p4_Lomo_ReDef_clean` | `Lomo_ReDef` | `A04_clean` | 0.6 | 31.66 | 0.8122 | 0.7238 | 1662.4 | 0.6988 | 10.85 |
| `p4_Lomo_ReDef_clean_nore` | `Lomo_ReDef` | `A04_clean` | 0.0 | 30.12 | 0.7490 | 0.6778 | 1475.0 | 0.5545 | 10.30 |
| `p4_Lustify_v1_raw` | `Lustify_v1` | `A04_raw` | 0.6 | 42.11 | 0.6845 | 0.6155 | 388.5 | 0.1075 | 5.65 |
| `p4_Lustify_v1_clean` | `Lustify_v1` | `A04_clean` | 0.6 | 39.27 | 0.8083 | 0.7062 | 594.3 | 0.1839 | 6.63 |
| `p4_CyberReal_V4_raw` | `CyberReal_V4` | `A04_raw` | 0.6 | 28.61 | 0.7394 | 0.6742 | 339.1 | 0.0678 | 5.17 |
| `p4_CyberReal_V4_clean` | `CyberReal_V4` | `A04_clean` | 0.6 | 25.84 | 0.8358 | 0.7428 | 491.1 | 0.2170 | 6.43 |

`A04_clean` (unobscured sleek hair + helper) lifted `cos_auth` on all 3 hosts versus `A04_raw`: `Lomo_ReDef +0.0472`, `Lustify_v1 +0.1238`, `CyberReal_V4 +0.0964`. `Realism Engine v3.1 @ 0.6` lifted `Lomo_ReDef` `A04_clean` by `+0.0632` (`0.7489709857 → 0.8122214977`, above `2ε = 0.06`). Both Phase 4 prompt texts contain `wet-slick`. User eye-read: `"wet"` / `"wet-slick"` contaminated Lustify and CyberReal outputs; `"windblown"` / `"flyaway"` blew hair out in Phases 1–3. Review routing marked `7/7` `human_required`. Elapsed sum `232.97s`.

### Phase 5 — dry `Lustify_v1` vs `CyberReal_V4` (`12` non-explicit stills)

Phoenix, `R0`, `S2` core `beta57` + Realism v3.1 `@ 0.6`. Prompt texts contain zero `wet` / `windblown` / `flyaway` / `teardrop`. Joined from Phase 5 `lab_eval.jsonl` + `stills_manifest.json`.

| Cell | Host | Prompt | Seed | s | `cos_auth` | `cos_auth_max` | `lap1024` | `spec%` | `noise` |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| `p5_crv4_a04_s101` | `CyberReal_V4` | `A04_dry` | 104101 | 29.39 | 0.8317 | 0.7626 | 477.9 | 0.3708 | 6.27 |
| `p5_crv4_a04_s102` | `CyberReal_V4` | `A04_dry` | 104102 | 25.58 | 0.8251 | 0.7383 | 522.4 | 0.2409 | 6.78 |
| `p5_crv4_a06_side` | `CyberReal_V4` | `A06_crimson_side` | 104101 | 25.55 | 0.7050 | 0.6261 | 463.7 | 0.0000 | 5.74 |
| `p5_crv4_a02_white` | `CyberReal_V4` | `A02_pastel_clean` | 104101 | 25.56 | 0.6747 | 0.6497 | 169.2 | 0.0489 | 3.71 |
| `p5_crv4_shelf_front` | `CyberReal_V4` | `S_shelf_front` | 104101 | 24.06 | 0.7209 | 0.6873 | 214.2 | 0.0046 | 3.71 |
| `p5_crv4_shelf_side` | `CyberReal_V4` | `S_shelf_side` | 104101 | 24.06 | 0.6607 | 0.6175 | 137.1 | 0.0000 | 3.11 |
| `p5_lust_a04_s101` | `Lustify_v1` | `A04_dry` | 104101 | 43.67 | 0.8152 | 0.7176 | 616.6 | 0.2052 | 6.82 |
| `p5_lust_a04_s102` | `Lustify_v1` | `A04_dry` | 104102 | 39.11 | 0.7736 | 0.7252 | 525.8 | 0.1089 | 6.36 |
| `p5_lust_a06_side` | `Lustify_v1` | `A06_crimson_side` | 104101 | 39.11 | 0.7220 | 0.6613 | 571.4 | 0.0000 | 6.09 |
| `p5_lust_a02_white` | `Lustify_v1` | `A02_pastel_clean` | 104101 | 39.08 | 0.6987 | 0.6362 | 213.6 | 0.0024 | 3.81 |
| `p5_lust_shelf_front` | `Lustify_v1` | `S_shelf_front` | 104101 | 39.08 | 0.6634 | 0.6146 | 175.9 | 0.0653 | 3.40 |
| `p5_lust_shelf_side` | `Lustify_v1` | `S_shelf_side` | 104101 | 39.12 | 0.7250 | 0.6483 | 140.8 | 0.0000 | 3.15 |

6-shot averages: `CyberReal_V4 0.7364` (`25.7s`) vs `Lustify_v1 0.7330` (`39.9s`). Scene split: Cyber wins `A04_dry` 2-seed stability (Cyber jitter `0.0066`, Lustify jitter `0.0416`) and `S_shelf_front`; Lustify wins `S_shelf_side`, `A02_pastel_clean` white-wall, and `A06_crimson_side`. Removing `"wet"` left identity inside `ε` on matched seed `104101`: CyberReal_V4 `0.8358 → 0.8317`, Lustify_v1 `0.8083 → 0.8152`. Review routing marked `12/12` `human_required`. Elapsed sum `393.37s`.

Live hang stress-probe on a scratch copy of these clothed stills (`ptosis_probe\SCORES.md`): `p5_crv4_shelf_front` opaque charcoal tank scored `drop 0.649`, `asym 0.239`, `committed`; `a02_white` / `a04_s101` parsed `camera: None` and `committed`; sharp `a06_side` stills were `rejected_blur` at hang `texture 131.9 / 126.4` while lab `lap1024 = 463.7 / 571.4`, with pose `yaw 14.6° / 15.5°`. That live receipt confirms the Grok clothed-hang audit. Hang numbers on these editorial stills stay a challenge log.

## Decision

1. **Q1 — Evidence before any improvement claim.** Every future generation or workflow change records a controlled `strength=0.0` base, a matched seed, and a `rly.lab_eval.v1` JSONL receipt before anyone claims the change improved identity, sharpness, highlight clip, or noise. A reused still from another character or an unmatched seed is not a base.
2. **Q2 — Production hosts stay locked.** Phases 3b–5 rows are now on disk (`60` stills, all `human_queue`). `MODEL_HOSTS.md` defaults stay unchanged until the user's final eye-read selection confirms stills on `Lustify_v1` / `Lomo_ReDef` / `CyberReal_V4` with `S2` and `Realism v3.1 @ 0.6`. Lab ranking tables are evidence, not a routing edit.
3. **Q3 — Do not mix metric methods.** `LANCZOS`+Gaussian (`scripts/rly_lab_readiness.py`) and `INTER_AREA`+median-blur (ADR `0046` corpus method) never share one comparison table. Cross-method `lap1024` or `noise_proxy` deltas are invalid.
4. **Q4 — Park `S1` until the daemon whitelist includes it.** Document that `LDSKrea2PresetSampler` is missing from the headless daemon `--whitelist-custom-nodes` list. Keep `S1_lds_ab2` parked until that class is explicitly added. A live `/object_info` or whitelist preflight belongs before the first render of any `S1` cell.
5. **Q5 — Muse vs Grok write boundaries.** Muse agents may write inside `D:\.000_CUI` and may do read-only reviews. Grok agents own cross-repo writes. Pytest that ran inside a Muse sandbox is re-checked unsandboxed before a wave is treated as verified.
6. **Q6 — Prompt hygiene and review-lane split.** Author captions are style-fidelity probes. Studio production / bust-shelf probes use sleek hair-lock prose (review brief name `P2_sleek`; Phase 5 measured `S_shelf_front` / `S_shelf_side`). Dry / editorial arms keep `wet`, `wet-slick`, `windblown`, `flyaway`, and `teardrop` out. Follow `rly.grok_cpu_audit.v1`. Hardening wave P1–P7 is in progress.
7. **Q7 — Hang on clothed editorial stills is a challenge log.** Phase 5 live `hang_ptosis_score.py` receipts showed clothed cells can `commit` drop / asymmetry, and hang `texture` can reject stills whose lab `lap1024` is sharp. Until P5/P7 land, those hang rows do not score bust shape and do not promote a host.

## Consequences

- ADR `0045`–`0047` now have Phase 0–5 measurements; their production defaults remain the pre-lab studio recipe until Q2 clears.
- `cos_base` / `mae_base` remaining null means this snapshot compared identity to author plates, not to the matched `strength=0.0` still. Future receipts should fill those fields from the Q1 base. `scripts/rly_lab_bench.py` does not yet wire those two fields.
- `S2` raised Phoenix identity and lowered Laplacian/noise versus `S0` on `P2 × R0`; eye read still decides whether smoother `S2` skin beats crunchier `S0` grain.
- Phase 1 Aspen `P2 × R2` `spec_clip_pct=0.8254` remains an eye-read outlier. Phase 4 chrome / neon and Phase 5 `A04_dry` glam cells also exceed whole-frame `0.2%`.
- Phase 4–5 JSONL is in this record (`7 + 12` rows, `60` total). `MODEL_HOSTS.md` still waits on the human eye read.
- `docs/rly/lab_krea2_author_ab/prompts_v1.json` still contains `soft windblown strands` on Phoenix `P2` and `loose flyaway strands` on Christine `P2`. Phase 5 dry prompts omitted those tokens.

## Validation

- Session JSONL receipts: Phase 0 `6` rows, Phase 1 `10`, Phase 2 `4`, Phase 3a `15`, Phase 3b `6`, Phase 4 `7`, Phase 5 `12` (`60` total), schema `rly.lab_eval.v1`
- `docs/rly/lab_krea2_author_ab/lab_manifest.json`
- `docs/rly/lab_krea2_author_ab/prompts_v1.json`
- `docs/rly/BENCH_METHODOLOGY.md`
- `scripts/rly_lab_bench.py`
- `python scripts/rly_lab_readiness.py validate-manifest --manifest docs/rly/lab_krea2_author_ab/lab_manifest.json`
- `python scripts/audit_adrs.py --strict`
- `python scripts/check_knowledge.py`
- Phase 4–5 JSONL and the Phase 5 hang `SCORES.md` exist; a human eye read is still required before any `MODEL_HOSTS.md` change
- Hardening wave P1–P7 is in progress; this validation list does not claim those patches landed
