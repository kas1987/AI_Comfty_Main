# ADR 0049: RLY lab CPU readiness evaluator, XY matrix hardening, and seam hygiene

- **Status:** Accepted
- **Date:** 2026-12-23
- **Decision owners:** User (auto-accept recommended) + Agent
- **Implementation:** Done (Waves 1A–1B + all 10 Stage 6 adversarial fixes verified outside sandbox; zero GPU renders, zero commits, `Models/` untouched while ADR-0048 downloads run)
- **Builds on:** `docs/adr/0043-rly-still-recipe-knobs-identity-eval-and-xy-matrix.md`, `docs/adr/0044-rly-author-corpus-embedded-metadata-and-workflow-diff.md`, `docs/adr/0045-rly-lab-prompt-density-secondary-triggers-and-headroom.md`, `docs/adr/0046-rly-lab-resolution-tiled-vae-and-highlight-rolloff.md`, `docs/adr/0047-rly-lab-two-stage-krea2-sampler-and-shift-sweep.md`, `docs/adr/0048-rly-lab-quarantined-challenger-weights-and-conditioning-rebalance.md`

## Context

Stage 2A parallel reviews (`muse-wonder-1.0` code review + `muse-spark-1.3` architecture review) on 2026-12-23 inspected the newly accepted ADRs `0045`–`0048` and `docs/rly/lab_krea2_author_ab/lab_manifest.json` alongside `scripts/rly_bust_render_kernel.py`, `scripts/rly_author_corpus.py`, `scripts/rly_identity_eval.py`, and `scripts/rly_xy_matrix.py`. Findings:

1. **Missing CPU readiness & normalized metrics seam (M5):** `lap@1024`, `spec>=250 %`, and `noise_proxy` gates referenced by ADR `0046` and `lab_manifest.json` (`author_verified_lap1024_ref: 393.4`, `target_spec_clip_pct_max: 0.2`) have no implementing script. `rly_author_corpus.py` computes native-res Laplacian only, and `rly_identity_eval.py` emits ArcFace cosine/MAE only.
2. **Existing deep seams available to reuse:** `rly_author_corpus.py` already implements strict `parse_constant` JSON loading, `64 MiB` / `50 MP` image safety caps, `fsync` + `os.link` atomic writes, and prompt-artifact/headroom/secondary-`trainedWords` feature detection regexes.
3. **XY matrix hardening gaps (H3, M7, L8, L9):** `scripts/rly_xy_matrix.py` still passes through scheme-less absolute/`file:///` thumbnails under `--link-mode none` (`:338`), fires `B`/`M` single-key hotkeys inside `INPUT`/`SELECT`/`TEXTAREA`/`contentEditable` (`:1204`), omits `flush()`/`os.fsync()` in `atomic_write_text()` (`:404`), and omits `rel="noopener"` on compare-modal ref links (`:1111`).
4. **Deferred runtime/manifest items (do not collide with in-flight ADR-0048 downloads):** ADR-`0048` challenger weight downloads are actively running on disk (`krea2_turbo_fp8_scaled.safetensors.part` observed growing). `lab_manifest.json`, `Models/`, `prompt_alignments.json`, and `RLY_Character_Still.json` stay strictly read-only in this loop. Kernel support for `VAEDecodeTiled`, `ModelSamplingAuraFlow`, `lds_krea_sampler`, and 2-stage `SamplerCustomAdvanced` is parked for Wave 2 once a lab-only workflow template is chosen.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — Single deep readiness module vs separate scripts:** Ship one CPU-only `scripts/rly_lab_readiness.py` (~180–260 lines, stdlib + lazy PIL/`cv2`/`numpy`) providing `validate_lab_manifest()`, `measure_image_metrics_1024()`, and `check_prompt_arm_text()`. *Rationale:* Highest depth/locality with zero new dependencies and zero `audit_generation_boundary.py` allowlist churn (`lap1024`, `spec_clip_pct`, `noise_proxy`). *Rejected:* Separate `rly_lab_eval.py` + `rly_prompt_lint.py` wrappers.
- **Q2 — Reuse `rly_author_corpus.py` internals vs copy regexes:** Import safety constants (`MAX_IMAGE_FILE_BYTES`, `MAX_IMAGE_PIXELS_LIMIT`), strict JSON helper, and artifact/headroom/secondary-descriptor helpers directly from `rly_author_corpus.py` rather than duplicating regexes. *Rationale:* Single source of truth for prompt-hygiene rules and `NaN`/`Infinity` rejection. *Rejected:* Forking regex constants.
- **Q3 — `--link-mode none` thumbnail contract in `rly_xy_matrix.py`:** Under `none`, drop any non-relative or `file:`/`http:`/`https:`/drive-letter/leading-slash thumbnail path instead of returning raw sanitized absolute strings. Only clean relative POSIX paths survive (or `None`). *Rationale:* Closes the privacy/path leak against `docs/rly/xy-matrix/PRODUCT.md` without breaking legitimate relative bundle previews. *Rejected:* Passing absolute paths through `none` mode.
- **Q4 — Hotkey, `fsync`, and `noopener` polish in `rly_xy_matrix.py`:** Guard `B`/`M` hotkeys against `INPUT`/`SELECT`/`TEXTAREA`/`contentEditable`, add `flush()` + `os.fsync()` before `os.replace()` in `atomic_write_text()`, and add `rel="noopener"` on compare-modal `target="_blank"` anchors. *Rationale:* All three are low-risk, reversible, and directly align code with `PRODUCT.md`. *Rejected:* Leaving known security/UX mismatches open.
- **Q5 — Live fences & Wave 2 deferral:** Do not modify `lab_manifest.json`, `Models/`, `prompt_alignments.json`, `RLY_Character_Still.json`, or `rly_bust_render_kernel.py` during Wave 1 while ADR-`0048` downloads are in flight. Park 2-stage sampler/`VAEDecodeTiled`/`ModelSamplingAuraFlow` kernel patching and `P1` anchor-uniformity notes for Wave 2. *Rationale:* Prevents write collisions and respects zero-GPU hard stop. *Rejected:* Editing workflow JSON or `Models/` concurrently with active downloads.
- **Q6 — Cloud/DOB & commit fences:** Zero GPU jobs, zero commits/pushes, zero deletes, enforce exclusion of `eliza_ibarra`, `georgia_metart`, `ines_cudna`, and archived under-21 slugs in `validate_lab_manifest()`. Remember Muse sandbox quirks: re-run pytest outside Muse to catch cross-drive `tmp_path` or `WinError 10013` issues, and remove any stray `pytest-of-*` temp directory inside repo root after verification. *Rationale:* Preserves all repo safety invariants. *Rejected:* Relying solely on sandboxed test runs.

## Wave Plan (Disjoint File Ownership)

- **Wave 1 (parallel, disjoint):**
  - **1A (`muse-wonder-1.0`):** `scripts/rly_lab_readiness.py`, `scripts/hub_tests/test_rly_lab_readiness.py` — CPU readiness validator (`lab_manifest.json` fences/SHA-256/anchor exclusions), `1024px`-normalized image metrics (`lap1024`, `spec_clip_pct`, `noise_proxy`), prompt-arm text hygiene validator (`check_prompt_arm_text`), reusing `rly_author_corpus.py`.
  - **1B (`muse-spark-1.3`):** `scripts/rly_xy_matrix.py`, `scripts/hub_tests/test_rly_xy_matrix.py` — Fix H3 (`none` thumb leak), M7 (`B`/`M` form-control guard), L8 (`atomic_write_text` `fsync`), L9 (compare-modal `rel="noopener"`), plus regression tests.
- **Merge owner (parent):** `docs/adr/0049-rly-lab-readiness-evaluator-and-xy-hardening.md`, `docs/adr/README.md`, independent non-sandboxed pytest + gate verification, stray `pytest-of-*` cleanup, and Stage 6 adversarial review (`muse-ember-1.1`) + fixes.

## Validation

- `D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe -m pytest scripts/hub_tests/test_rly_lab_readiness.py scripts/hub_tests/test_rly_xy_matrix.py scripts/hub_tests/test_rly_author_corpus.py -q`
- `python scripts/rly_lab_readiness.py validate-manifest --manifest docs/rly/lab_krea2_author_ab/lab_manifest.json`
- `python scripts/audit_adrs.py --strict`
- `python scripts/audit_generation_boundary.py --strict`
- `python scripts/check_knowledge.py`
