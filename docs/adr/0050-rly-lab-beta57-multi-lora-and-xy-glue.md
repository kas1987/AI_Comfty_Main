# ADR 0050: Core `beta57` scheduler, multi-LoRA lab graphs, `still_path` E2E glue, and XY payload adapter

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User (auto-accept recommended) + Agent
- **Implementation:** Done (Waves 1A–1D + cross-family Stage 6 Muse Ember/Opus 5.6 fixes verified across `.000_CUI` and `.102_Chromatic_Tele`; zero GPU renders, zero commits, `Models/` untouched)
- **Builds on:** `docs/adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md`, `docs/adr/0045-rly-lab-prompt-density-secondary-triggers-and-headroom.md`, `docs/adr/0046-rly-lab-resolution-tiled-vae-and-highlight-rolloff.md`, `docs/adr/0047-rly-lab-two-stage-krea2-sampler-and-shift-sweep.md`, `docs/adr/0048-rly-lab-quarantined-challenger-weights-and-conditioning-rebalance.md`, `docs/adr/0049-rly-lab-readiness-evaluator-and-xy-hardening.md`

## Context

Loop 2 Stage 2A parallel reviews (`muse-wonder-1.0`, `muse-spark-1.3`, `grok-4.7`, `claude-opus-5-6`) on 2026-12-23 confirmed all four ADR-`0048` challenger weights landed at exact byte sizes on disk (including verified distinct LoKr weights between `realism_engine_krea2_v2` and `v3.1` despite identical file size), and exposed four concrete CPU-fixable blockers before running a minimal **41-render / ~36 GPU min** smoke matrix:

1. **Missing `beta57` node assumption:** `rly_lab_workflow.py` flagged `beta57` missing from `SCHEDULER_NAMES`, but ComfyUI core ships `BetaSamplingScheduler(alpha=0.5, beta=0.7)` (`comfy_extras/nodes_custom_sampler.py:160`) + `SplitSigmas` — matching `beta57` without installing `RES4LYF`. Plain `beta` shifts Pass 1/Pass 2 sigma endpoints materially (`0.414` vs `0.252`).
2. **Single-LoRA & colliding filename prefix:** `rly_lab_workflow.py` accepts only one LoRA (cannot run `Realism Engine @ 0.6` + `Phoenix @ 1.0`) and emits `SaveImage` prefixes containing only `{res}_{sampler}` (risking overwrites/misattribution across hosts, anchors, prompts, strengths, and seeds).
3. **E2E key mismatch & missing XY adapter:** `rly_identity_eval.py:_item_path()` rejects `still_path` (only `path|image|file`), and no adapter converts `rly.lab_eval.v1` JSONL + `stills_manifest.json` directly into an interactive `rly_xy_matrix.py` dashboard payload.
4. **Cross-repo stability:** `D:\.102_Chromatic_Tele` already expects the exact 13-key `rly.lab_eval.v1` contract (`schema, slug, still_path, sha256, lap1024, spec_clip_pct, noise_proxy, max_edge, spec_threshold, cos_auth, cos_auth_max, cos_base, mae_base`). Keeping those exact 13 keys untouched avoids cross-repo churn; arm metadata (`res_arm`, `sampler_arm`, `seed`) stays in `stills_manifest.json` and is joined by `build_lab_xy_payload()`.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — `beta57` implementation:** Use core `BetaSamplingScheduler(alpha=0.5, beta=0.7)` + `SplitSigmas` for `S2` (no `RES4LYF` install, no poor `beta` substitution). *Rationale:* Zero extra custom nodes, exact schedule shape. *Rejected:* Plain `beta` or unrequested custom-node installs.
- **Q2 — Multi-LoRA + collision-free prefixes:** Add optional `--lora2` / `--lora2-strength` (`0.0` omitted) and encode `(res, sampler, host_stem, anchor, prompt_arm, lora_tag, seed)` in `SaveImage` `filename_prefix`. *Rationale:* Unlocks `Realism Engine + Phoenix` and guarantees traceable outputs before spending GPU time. *Rejected:* Overwriting `{res}_{sampler}` prefixes.
- **Q3 — Preserve exact 13-key `rly.lab_eval.v1` contract:** Do not add fields to `rly.lab_eval.v1`. Join `res_arm`/`sampler_arm`/`seed` from `stills_manifest.json` inside `rly_xy_matrix.py:build_lab_xy_payload()`. *Rationale:* Zero cross-repo breakage with `.102` `review_lane.py`. *Rejected:* Breaking 13-key parity mid-flight.
- **Q4 — `still_path` support in `rly_identity_eval.py`:** Accept `still_path` alongside `path|image|file` in `_item_path()`. *Rationale:* Single-line deepening eliminates manual manifest conversion. *Rejected:* Separate wrapper script.
- **Q5 — GPU hard stop:** Zero GPU renders, zero `MODEL_HOSTS.md` default flips, zero `Models/` mutations, and zero commits in this wave. Present the 41-render / ~36-min smoke matrix options after CPU verification completes. *Rationale:* GPU time requires explicit user go-ahead. *Rejected:* Auto-queueing `:8188`.

## Wave Plan (Disjoint File Ownership)

- **Wave 1A (`grok-4.7`, `.102_Chromatic_Tele`):** `review_lane.py`, `review_lane_cpu.py`, `test_review_lane.py`, `test_review_lane_cpu.py` — `--rly-roster` plumbing + strict `--lab-eval-jsonl` (`rly.lab_eval.v1`) consumer + `lab_gates` summary + full negative tests.
- **Wave 1B (`muse-wonder-1.0`, `.000_CUI`):** `scripts/rly_lab_workflow.py`, `scripts/hub_tests/test_rly_lab_workflow.py` — core `BetaSamplingScheduler(0.5, 0.7)` + `SplitSigmas` for `S2`, optional 2nd LoRA slot, collision-free `filename_prefix`.
- **Wave 1C (`muse-spark-1.3`, `.000_CUI`):** `scripts/rly_identity_eval.py`, `scripts/hub_tests/test_rly_identity_eval.py` — accept `still_path` in `_item_path()` + regression tests.
- **Wave 1D (`claude-opus-5-6`, `.000_CUI`):** `scripts/rly_xy_matrix.py`, `scripts/hub_tests/test_rly_xy_matrix.py` — `build_lab_xy_payload(lab_eval_jsonl, stills_manifest)` adapter + strict validation + tests.
- **Merge owner (parent):** `docs/adr/0050-*.md`, `docs/adr/README.md`, Stage 6 cross-family adversarial review, non-sandboxed gates, and final GPU smoke decision card.

## Validation

- `.102`: `pytest .70_NSFW_Pipeline/scripts/tests/test_review_lane.py .70_NSFW_Pipeline/scripts/tests/test_review_lane_cpu.py .70_NSFW_Pipeline/scripts/tests/test_human_queue_to_html.py -q`, `audit_adrs.py --strict`, `audit_lab.py --strict`
- `.000_CUI`: `pytest scripts/hub_tests/test_rly_lab_workflow.py scripts/hub_tests/test_rly_identity_eval.py scripts/hub_tests/test_rly_xy_matrix.py scripts/hub_tests/test_rly_lab_readiness.py -q`, `rly_lab_workflow.py matrix-dry-run`, `audit_adrs.py --strict`, `audit_generation_boundary.py --strict`, `check_knowledge.py`
