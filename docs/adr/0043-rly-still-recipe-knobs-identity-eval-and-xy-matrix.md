# ADR 0043 — RLY still recipe knobs, cached ArcFace eval, and reusable XY matrix

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User (auto-accept recommended) + Agent
- **Implementation:** Implemented (CPU tooling verified; host switch and E vs D default remain Proposed pending true Lomo strength=0.0 base + iPad sign-off)
- **Deepens:** `docs/adr/0041-rly-shared-bust-render-kernel.md`, `docs/adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md`
- **Sibling contract:** `D:\.110_Chromatic_Nodes\docs\adr\0027-rly-plate-fallback-trigger-dedup-and-zone-contract.md`

## Context

On 2026-12-23, a live diagnosis of RLY same-woman leakage found three compounding issues:

1. Four active cards (`Chelsea`, `Cora`, `Raegan`, `Steph`) had no `author/01.jpg` and silently dropped their LoRA (`plate_abstained=True`, `loras=[]`). Thirty-six `author/*.jpg` files across `RLY_Thot` were misnamed `ftyp` MP4 clips and were renamed reversibly to `.mp4` (undo manifest in session scratch `rly_mp4_rename_2026-12-23/rename_manifest_undo.json`).
2. `scripts/rly_bust_render_kernel.py` only patched `character`, `strength`, and `plate` on `Chromatic_RLYCharacter` and never patched `include_text_layers`, `z1_framing`..`z5_finish`, or optional `unet_name`. Consequently, production Round 2 and side-series runners silently inherited the old arm-A defaults (`(0.0, 0.8, 1.0, 1.0, 0.2)`, `include_text_layers=False`, 416/512 tensors).
3. A 3-checkpoint × 6-arm `RLY Phoenix` A/B run (`gonzaLomoKrea2_v50_fp8`, `lustify-v10-krea-turbo-fp8`, `CyberRealistic_Krea2_V4.0_int8_convrot`) showed dramatic ArcFace gains for full unstripped zones + `include_text_layers=True` + R2 appearance descriptors (`E_full_r2_prompt`). However, Stage 2A code review flagged a **Critical rigor gap**: Lomo's `0_no_lora_base` cell reused a `Chelsea R1` still instead of a true `strength=0.0` Phoenix render. Cross-checkpoint host switching and locking `E` vs `D` must therefore remain **Proposed** until a matched-base rerun and human iPad review complete.

## Decision

Auto-accepted `adhd-grilling` decisions (zero GPU spend, zero pushes, zero deletes):

- **Q1 (Recipe knob surface) → B:** Extend `patch_rly_still()` in `scripts/rly_bust_render_kernel.py` to accept optional `include_text_layers`, `zones` (`z1`..`z5` mapping to `z1_framing`..`z5_finish`), and optional `unet_name` override from the recipe. Missing keys preserve template/node defaults cleanly for backward compatibility. Upgrade `_first_valid_plate()` to skip `ftyp` video brands and fall back to root readable images matching `.110` ADR-0027.
- **Q2 (Lock scope before iPad sign-off) → B:** Accept the protocol, kernel knobs, MP4 rename provenance, and promoted CPU tooling now. Keep **checkpoint host selection** (`CyberRealistic V4 INT8` vs `Lomo v50 FP8` vs `Lustify v10 FP8`) and **recipe default (`E` vs `D`)** explicitly **Proposed** pending a true Lomo `strength=0.0` Phoenix base still and human iPad visual review. Do not change `MODEL_HOSTS.md` defaults.
- **Q3 (Cached ArcFace evaluator) → B:** Promote a reusable, CPU/CUDA-selectable evaluator `scripts/rly_identity_eval.py` that caches each character's `author/` ArcFace centroid on disk (`--cache-dir`, invalidating on source mtime/size), outputs strict JSON (`allow_nan=False`), and supports `--device {auto,cpu,cuda}` without requiring GPU during unit tests.
- **Q4 (Reusable XY Matrix HTML builder) → B:** Promote a schema-driven, self-contained HTML builder `scripts/rly_xy_matrix.py` supporting switchable X/Y axes, Swap X↔Y, row/column zoom, multi-select side-by-side compare, metric highlights, density `S/M/L`, safe `js_embed` escaping, and explicit `--link-mode {file,relative,none}` (so server rewrites are not required to avoid leaking `file:///` links). Keep `apps/rly-hitl/` strictly canon/read-only (ADR 0037).
- **Q5 (Documentation & existing ADRs) → B:** Record the Phoenix findings, `36`-file MP4 rename provenance, and `.110` ADR-0027 inputs in the Veil playbook at D:\.135_Veil_RLY without rewriting unreviewed manifests or flipping `0034`/`0035` from `Proposed`.

## Validation

- `scripts/hub_tests/test_rly_bust_render_kernel.py` (patching `include_text_layers`, `z1_framing`..`z5_finish`, `unet_name`, missing-key compat, `ftyp` video skip + root `.jpeg` plate resolution)
- `scripts/hub_tests/test_rly_identity_eval.py` (centroid caching, mtime invalidation, mocked ArcFace embedding/cosine math, strict JSON, CPU/CUDA device selection)
- `scripts/hub_tests/test_rly_xy_matrix.py` (schema validation, `</script>` / `<!--` escaping, link-mode handling, `node --check` on extracted JS when node exists)
- `python scripts/audit_adrs.py --strict`
- `python scripts/audit_generation_boundary.py --strict`
- `python scripts/check_knowledge.py`

## Consequences

- Future RLY audits can pin `host`, `zones`, and `include_text_layers` directly in `recipe.json` using the production `RLY_Character_Still.json` graph (no `Chromatic_LoraPicker` detour).
- Cached ArcFace centroids cut repeated `author/` embedding overhead on CPU sweeps while unlocking CUDA speed when VRAM is idle.
- `scripts/rly_xy_matrix.py` turns the Phoenix XY explorer into a reusable hub tool for `0034`/`0035`, `Chelsea`/`Cora`/`Raegan`/`Steph` re-renders, and multi-checkpoint audits.
- No GPU run, no host switch, and no `0034`/`0035` acceptance occur in this ADR.
