# Architecture decision records — D:\.000_CUI

> **Ownership split (Phase 4):** The 28 cast ADRs `0008–0031`, `0033`, `0036–0037`, and `0040` live in `D:\.135_Veil_RLY\docs\adr\`. This catalog keeps the 24 records this hub still owns: `0001–0007`, `0032`, `0034`, `0035`, `0038`, `0039`, and `0041–0052`.

`docs/adr/` records decisions this runtime hub owns: which host renders a lane, what a
generation run pins, and where this repository's job stops and a sibling's starts.
The RLY render-lab notes that remain here are in
[`docs/rly/README.md`](../rly/README.md). Cast playbook and identity-lock history
live in `D:\.135_Veil_RLY`.
Numbers are qualified by folder in prose: write
`docs/adr/0002-bust-gravity-generation-cells-and-framing.md`, never an unqualified
number when a sibling sequence could apply.

Sibling homes that outrank this repo on their own subjects:

| Subject | Owner | Sequence |
|---|---|---|
| Bust-gravity measurement math, range matrix, compliance curve, sweep, pixel challenges | `D:\.101_Persona_Metadata_Atlas\docs\adr\` | ADR-0028 – ADR-0034 |
| Calibration ledger writer and schema (`cui_realism_calibration.db`) | `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\docs\adr\` | 0001, 0006, 0008 |

| Record | Subject | Status/date/owner evidence |
|---|---|---|
| `docs/adr/0001-fresh-git-baseline.md` | Fresh git baseline (governance-only object store) | Accepted 2026-11-21; see record |
| `docs/adr/0002-bust-gravity-generation-cells-and-framing.md` | Bust-gravity generation cells, framing anchors, and prompt targets | Accepted 2026-12-21; User + Agent (Gemini Math review 2026-12-19); run-spec validator landed, GPU cohort render not run |
| `docs/adr/0003-calibration-cohort-runs-pin-their-renderer.md` | A calibration cohort run pins its renderer; a retarget is a new run row | Accepted 2026-12-21; User + Agent (Gemini Math review 2026-12-19); pin validator and hash replay-check landed, GPU re-render not run |
| `docs/adr/0004-bust-gravity-boundary-for-the-generation-lane.md` | Bust-gravity boundary: render inputs here, math in .101, ledger in .102 | Accepted 2026-12-21; User + Agent (Gemini Math review 2026-12-19); generation-boundary audit landed |
| `docs/adr/0005-workflow-library-lanes-and-museum-placement.md` | Workflow lanes, museum placement, production audit scope | Accepted 2026-12-21; User (auto-accept recommended) + Agent; see record |
| `docs/adr/0006-krea2-quick-loop-templates-and-seams.md` | Krea-2 quick-loop templates (`Studio/Templates/`) and interjection seams | Accepted 2026-12-21; User (auto-accept recommended) + Agent; see record |
| `docs/adr/0007-weight-download-integrity-boundary.md` | Verify queued weights before publication | Accepted 2026-12-21; implemented, expanded sidecar suite has an unavailable optional dependency |
| `docs/adr/0032-rly-bust-baseline-ledger.md` | Adult RLY bust baseline uses one shared prompt and a rebuildable ledger | Accepted 2026-12-21; User + Agent; recipe, ledger, and projection landed |
| `docs/adr/0034-rly-bust-baseline-round2-identity-clause-pin.md` | Round 2 bust baseline restores sanitized author appearance clause | Accepted 2026-12-24; User (HITL sign-off); 41/41 identity-recovery stills rendered |
| `docs/adr/0035-rly-lean-side-pole-imf-gate-before-body-lock.md` | Lean-side pole and IMF gate before locking any RLY Veil body | Accepted 2026-12-24; User (HITL sign-off); 30/30 side-pole + 57/57 pure-side stills rendered |
| `docs/adr/0038-weekly-hub-maintenance-read-only-audit-hooks.md` | Weekly hub maintenance adds read-only ADR, workflow, and allowlist audits | Accepted 2026-12-21; User (auto-accept recommended) + Agent; weekly hooks landed |
| `docs/adr/0039-chromatic-router-venv-and-overnight-gpu-contract.md` | Canonical Chromatic Router venv and overnight GPU coexistence contract | Accepted 2026-12-21; User (auto-accept recommended) + Agent; fail-closed parse landed |
| `docs/adr/0041-rly-shared-bust-render-kernel.md` | Adult RLY bust lanes share one render kernel | Accepted 2026-12-22; User (auto-accept recommended) + Agent; four runners migrated, deepened by ADR 0042 |
| `docs/adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md` | RLY bust kernel manifest hardening, side-framing hygiene, and catalog/ADR gate tightening | Accepted 2026-12-23; User (auto-accept recommended) + Agent; Waves 1–2 + Stage 6 fixes verified on CPU |
| `docs/adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md` | RLY still recipe knobs, cached ArcFace eval, and reusable XY matrix | Accepted 2026-12-23; User (auto-accept recommended) + Agent; Implemented (CPU tooling verified; host switch and E vs D default remain Proposed pending true Lomo strength=0.0 base + iPad sign-off) |
| `docs/adr/0044-rly-author-corpus-embedded-metadata-and-workflow-diff.md` | RLY author corpus embedded metadata harvest, workflow diff, and macro pipeline report | Accepted 2026-12-23; User (auto-accept recommended) + Agent; Done (Waves 1A–1B + Stage 6 Grok fixes verified on CPU; DB + dashboard + report emitted; zero GPU renders, zero commits) |
| `docs/adr/0045-rly-lab-prompt-density-secondary-triggers-and-headroom.md` | Confined RLY lab lane: prompt density, secondary triggers, and headroom | Accepted 2026-12-23; User + Agent; Measured 2026-12-23 Phases 0–1 (P0/P1/P2); production defaults unchanged pending Phase 3b eye read |
| `docs/adr/0046-rly-lab-resolution-tiled-vae-and-highlight-rolloff.md` | Confined RLY lab lane: native resolution, tiled VAE, and highlight roll-off | Accepted 2026-12-23; User + Agent; Measured 2026-12-23 Phase 1 (R0/R1/R2); production 832x1216 unchanged pending Phase 3b eye read |
| `docs/adr/0047-rly-lab-two-stage-krea2-sampler-and-shift-sweep.md` | Confined RLY lab lane: 2-stage Krea-2 sampler and AuraFlow shift sweep | Accepted 2026-12-23; User + Agent; Measured Phases 0–5 (S0/S2/S3 complete; S1 parked 2026-12-24); S2_christine_2stage core beta57 locked as RLY lab core recipe |
| `docs/adr/0048-rly-lab-quarantined-challenger-weights-and-conditioning-rebalance.md` | Confined RLY lab lane: quarantined challenger weights and conditioning rebalance | Accepted 2026-12-23; User + Agent; Done for weight staging (4/4 SHA-256 verified; conditioning Security GO / Conditional GO; MODEL_HOSTS unchanged) |
| `docs/adr/0049-rly-lab-readiness-evaluator-and-xy-hardening.md` | RLY lab CPU readiness evaluator, XY matrix hardening, and seam hygiene | Accepted 2026-12-23; User (auto-accept recommended) + Agent; Done (Waves 1A–1B + Stage 6 Muse Ember 10/10 fixes verified on CPU; zero GPU renders, zero commits) |
| `docs/adr/0050-rly-lab-beta57-multi-lora-and-xy-glue.md` | Core `beta57` scheduler, multi-LoRA lab graphs, `still_path` E2E glue, and XY payload adapter | Accepted 2026-12-23; User (auto-accept recommended) + Agent; Done (Waves 1A–1D + Stage 6 cross-family fixes verified; `.000_CUI` 437 passed, `.102` 66 passed; zero GPU renders, zero commits) |
| `docs/adr/0051-empirical-bench-results-and-continuous-evidence-loop.md` | Empirical RLY lab bench results and continuous evidence loop | Accepted 2026-12-23; User + Agent; 60 `rly.lab_eval.v1` rows (Phases 0–5 complete; `scripts/rly_lab_bench.py` landed; P1–P7 + Stage 6 fixes verified; `MODEL_HOSTS.md` RLY host roles locked 2026-12-23) |
| `docs/adr/0052-rly-hub-author-vault-dual-read-and-meter-method-ids.md` | RLY hub author-vault dual-read hardening and cross-repo meter method IDs | Accepted 2026-12-24; User (auto-accept recommended) + Agent; Done (Waves 1–2 + Stage 6 adversarial PASS verified on CPU) |

## Template

Start from [`ADR_TEMPLATE.md`](ADR_TEMPLATE.md). Preserve unknown metadata as
`Not recorded`; do not invent an owner or decision date. Use `Accepted`,
`Proposed`, `Deprecated`, or `Superseded` only when supported by a recorded
decision. A claim that can drift names its time scope or the command that measures
it. Run `python scripts/audit_adrs.py --strict` before committing a new record; it
checks the Status header, this catalog, and that any `scripts/` or `docs/` path a
record names exists.
