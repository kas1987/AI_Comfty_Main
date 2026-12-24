# Architecture decision records — D:\.000_CUI

> **Ownership split (Phase 3, copy-first):** The 28 cast ADRs `0008–0031`, `0033`, `0036–0037`, and `0040` are now mirrored in `D:\.135_Veil_RLY\docs\adr\`. This catalog keeps every existing row until Phase 4 de-dup. Render-lab ADRs `0032`, `0034`, `0035`, and `0041–0051` (including `0044` author corpus and `0051` empirical evidence loop) stay owned here, alongside `0001–0007` and `0038–0039`.

`docs/adr/` records decisions this runtime hub owns: which host renders a lane, what a
generation run pins, which RLY identity lock a character still must match, and where
this repository's job stops and a sibling's starts.
The RLY takeover sequence, findings, and open work are in
[`docs/rly/PLAYBOOK.md`](../rly/PLAYBOOK.md).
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
| `docs/adr/0008-rly-aspen-identity-lock.md` | Tracked RLY Aspen identity lock; author plates win; host and strength stay unlocked until graded | Accepted 2026-12-21; User (auto-accept recommended) + Agent; validator landed |
| `docs/adr/0009-rly-roster-identity-locks.md` | Lock-ready RLY roster identity locks; blocked cards stay unlocked | Accepted 2026-12-21; User + Agent; 51 locks landed |
| `docs/adr/0010-rly-character-profiles-and-prompt-body.md` | RLY character profiles for background, personality, and prompt body | Accepted 2026-12-21; User + Agent; 82 profiles landed |
| `docs/adr/0011-rly-profile-vitals-and-measurement-ranges.md` | Sourced RLY vitals; birthday, sign, and numeric measurements stay unlocked until evidenced | Superseded by ADR 0012; 2026-12-21; User + Agent; profile schema v2 landed |
| `docs/adr/0012-rly-veil-canon-profiles-stay-off-author-cards.md` | Authored Veil canon lives on hub profiles; author cards stay sidecars | Accepted 2026-12-21; User + Agent; first ten profiles authored |
| `docs/adr/0013-rly-roster-veil-sister-alignment.md` | Each RLY Veil character is tied to one Veil sister | Accepted 2026-12-21; User + Agent; 82 profiles authored and sister-tied |
| `docs/adr/0014-rly-sister-personality-coin.md` | RLY primary and tertiary personality follow the sister coin | Accepted 2026-12-21; User + Agent; 82 personality layers landed |
| `docs/adr/0015-rly-social-circles-follow-extraversion.md` | RLY social circles follow extraversion | Accepted 2026-12-21; User + Agent; 82 social circles landed |
| `docs/adr/0016-rly-bisexual-former-partners.md` | A few bisexual RLY characters have former partners | Accepted 2026-12-21; User + Agent; three ex pairs landed |
| `docs/adr/0017-rly-desire-spectrum-age-gated.md` | RLY desire is authored for ages 21 and older | Accepted 2026-12-21; User + Agent; 78 authored, 4 withheld |
| `docs/adr/0018-rly-lifestyle-class-and-work.md` | RLY lifestyle covers class, school, work, clothes, and car | Accepted 2026-12-21; User + Agent; 82 lifestyles landed |
| `docs/adr/0019-rly-lived-in-home-and-week.md` | RLY profiles carry lived-in home, week, and presence | Accepted 2026-12-21; User + Agent; 82 lived blocks landed |
| `docs/adr/0020-rly-mbti-and-famous-inspiration.md` | RLY characters carry an MBTI type and a famous-person inspiration | Accepted 2026-12-21; User + Agent; 82 MBTI types landed |
| `docs/adr/0021-rly-voice-accents-for-tts.md` | RLY voices carry specific accents and TTS sample lines | Accepted 2026-12-21; User + Agent; 82 voice blocks landed |
| `docs/adr/0022-rly-visual-accent-alignment.md` | RLY accents record visual alignment without forcing a match | Accepted 2026-12-21; User + Agent; 82 visual notes landed |
| `docs/adr/0023-rly-atlas-cross-artifact-audit-and-hardening.md` | Cross-artifact RLY Atlas audit seam and validator hardening across ADRs 0008–0022 | Accepted 2026-12-21; User (auto-accept recommended) + Agent; implemented and verified |
| `docs/adr/0024-rly-atlas-frozen-sql-projection.md` | Frozen, deterministic, schema-driven SQLite projection of the RLY Atlas | Accepted 2026-12-21; User + Agent; DDL, builder, views, and tests landed |
| `docs/adr/0025-rly-deterministic-psychometrics.md` | RLY profiles have deterministic micro and macro psychometrics (`rly.psychometrics.v2` + SQLite projection) | Accepted 2026-12-21; User (auto-accept recommended) + Agent; hardened v2 and projected into rly_atlas.db |
| `docs/adr/0026-rly-sparse-health-layers.md` | A few RLY profiles carry mental, medical, or unevaluated health layers | Accepted 2026-12-21; User + Agent; 8 authored, 74 none |
| `docs/adr/0027-rly-sparse-national-service.md` | One or two RLY profiles carry ordinary national service | Accepted 2026-12-21; User + Agent; Phoenix and Annika authored |
| `docs/adr/0028-rly-hitl-lived-in-review.md` | RLY profile work includes a timestamped HITL lived-in review | Accepted 2026-12-21; User + Agent; first five-profile review recorded |
| `docs/adr/0029-rly-hitl-profile-viewer.md` | RLY HITL review uses a local Vite and Rust profile viewer | Accepted 2026-12-21; User + Agent; viewer landed |
| `docs/adr/0030-rly-prompt-alignments.md` | RLY first-run prompt alignments pin author-card identity clauses | Accepted 2026-12-21; User + Agent; 82-card roster landed |
| `docs/adr/0031-rly-atlas-bust-reference-compare.md` | RLY bust alignment compares against Atlas band and cup references | Accepted 2026-12-22; User + Agent; catalog, census, and compare graph landed |
| `docs/adr/0032-rly-bust-baseline-ledger.md` | Adult RLY bust baseline uses one shared prompt and a rebuildable ledger | Accepted 2026-12-21; User + Agent; recipe, ledger, and projection landed |
| `docs/adr/0033-rly-under-21-cards-are-archived.md` | Under-21 RLY cards leave the active roster | Accepted 2026-12-22; User + Agent; four cards archived |
| `docs/adr/0034-rly-bust-baseline-round2-identity-clause-pin.md` | Round 2 bust baseline restores sanitized author appearance clause | Proposed 2026-12-21; 41/41 identity-recovery stills rendered; HITL open |
| `docs/adr/0035-rly-lean-side-pole-imf-gate-before-body-lock.md` | Lean-side pole and IMF gate before locking any RLY Veil body | Proposed 2026-12-21; 30/30 side-pole + 57/57 pure-side stills rendered; dual-view lock open |
| `docs/adr/0036-rly-lived-in-de-templating-and-confidence-gate.md` | Holistic population review, template-seam tracking, and `C_pre` gating | Accepted 2026-12-21; User (auto-accept recommended) + Agent; validate and pytest landed |
| `docs/adr/0037-rly-hitl-viewer-contract-and-notes-boundary.md` | RLY HITL viewer stays read-only canon with sidecar notes | Accepted 2026-12-21; User (auto-accept recommended) + Agent; history read path landed |
| `docs/adr/0038-weekly-hub-maintenance-read-only-audit-hooks.md` | Weekly hub maintenance adds read-only ADR, workflow, and allowlist audits | Accepted 2026-12-21; User (auto-accept recommended) + Agent; weekly hooks landed |
| `docs/adr/0039-chromatic-router-venv-and-overnight-gpu-contract.md` | Canonical Chromatic Router venv and overnight GPU coexistence contract | Accepted 2026-12-21; User (auto-accept recommended) + Agent; fail-closed parse landed |
| `docs/adr/0040-rly-analysis-findings-as-historical-metadata.md` | RLY analysis findings persist as historical per-character metadata | Accepted 2026-12-21; User (auto-accept recommended) + Agent; history module and viewer read path landed |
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

## Template

Start from [`ADR_TEMPLATE.md`](ADR_TEMPLATE.md). Preserve unknown metadata as
`Not recorded`; do not invent an owner or decision date. Use `Accepted`,
`Proposed`, `Deprecated`, or `Superseded` only when supported by a recorded
decision. A claim that can drift names its time scope or the command that measures
it. Run `python scripts/audit_adrs.py --strict` before committing a new record; it
checks the Status header, this catalog, and that any `scripts/` or `docs/` path a
record names exists.
