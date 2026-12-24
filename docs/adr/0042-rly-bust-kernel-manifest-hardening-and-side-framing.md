# ADR 0042: RLY bust kernel manifest hardening, side-framing hygiene, and catalog/ADR gate tightening

- **Status:** Accepted
- **Implementation:** Done (Waves 1–2 + Stage 6 adversarial fixes verified on CPU; zero GPU renders)
- **Verified by:** `pytest scripts/hub_tests/test_rly_bust_render_kernel.py scripts/hub_tests/test_rly_bust_baseline.py scripts/hub_tests/test_rly_bust_round2.py scripts/hub_tests/test_rly_bust_angles.py scripts/hub_tests/test_rly_bust_side_series.py scripts/hub_tests/test_rly_atlas_bust_refs.py scripts/hub_tests/test_audit_adrs.py`, `python scripts/rly_atlas_bust_refs.py validate --no-workstation`, `python scripts/audit_generation_boundary.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-23
- **Decision owners:** User (auto-accept recommended) + Agent
- **Supersedes:** None (deepens the Veil cast ADR at D:\.135_Veil_RLY\docs\adr\0031-rly-atlas-bust-reference-compare.md and `docs/adr/0041-rly-shared-bust-render-kernel.md`)

## Context

Two parallel Stage 2A reviews (Code + Architecture) on `D:\.000_CUI` following commit `d3789ca` (`promote rahyndee_james to 32C primary, exclude eliza_ibarra`) surfaced concrete, CPU-verifiable defects across the RLY bust runners, Atlas reference validator, and ADR auditor:

1. **Kernel & caller gaps:** `patch_rly_still()` silently no-ops when required node types/slots are absent; `render_still()` reuse omits dimension validation (`expected_size`) and skips auto-plate selection when `recipe["plate"]` is `None`/`""`; all four runners duplicate the manifest/checkpoint loop and overwrite `prompt_id`/`elapsed_s`/`review_status` on reuse; `scripts/rly_bust_baseline.py` retains 7 dead private-seam wrappers and 2 dead constants.
2. **Side-series prompt & framing defects:** `scripts/rly_bust_side_series.py` and `scripts/rly_bust_angles.py` embed positive-prompt negation (`"no back arch"`, `"NO arm anywhere beside or covering her breasts"`) inside a `ConditioningZeroOut` / `CFG=1.0` graph, render horizontal/wide side poses inside portrait `832x1216`, conflate nominal target `pitch_deg` with measured torso pitch (`30°` vs `"about 40 degrees"` vs `~60–75°` observed), lack `--lora-strength` / `--width` / `--height` overrides, and cite `ADR-0030` unqualified (colliding with the Veil cast ADR at D:\.135_Veil_RLY\docs\adr\0030-rly-prompt-alignments.md).
3. **Appearance sanitizer & catalog validation gaps:** `sanitize_appearance_clause()` uses raw substring checks (`"ass"`, `"hip"`, `"cup"`, `"bust"`, `"boob"` risk stripping benign descriptors like `"glasses"` or `"classic"`); `is_trigger_only_clause()` is case-sensitive. the Veil catalog at D:\.135_Veil_RLY\cast\registries\atlas_bust_references.json records `eliza_ibarra`'s exclusion in prose only; D:\.135_Veil_RLY\scripts\rly_atlas_bust_refs.py skips uniqueness, cell/plate cross-checks, `rly_still` checks, tissue conflict checks, and structured `OSError` handling.
4. **ADR audit blind spots:** `scripts/audit_adrs.py` omits `.sql` artifacts and checks only substring presence of ADR filenames in `docs/adr/README.md`, not status parity.

## Grilling Decisions (Auto-Accepted)

- **Decision owners:** User (auto-accept recommended) + Agent
- **Q1 — `run_manifest_lane()` seam vs leaving 4 copied loops:** Add `run_manifest_lane()` in `scripts/rly_bust_render_kernel.py` that merges reused rows onto existing metadata (`prompt_id`, `elapsed_s`, `subject_prompt`, `review_status`) and checkpoints incrementally; migrate `round2`, `angles`, and `side_series` onto it and delete the 7 dead wrappers + 2 dead constants in `rly_bust_baseline.py`. *Rationale:* Fixes a real metadata-clobbering bug and eliminates private-seam leaks. *Rejected:* Keeping 4 copies until a GPU run.
- **Q2 — Strict `patch_rly_still()` & `expected_size` reuse check:** Raise `RuntimeError` if any required node/slot (`Chromatic_RLYCharacter`, `subject`/`action`, `KSampler`, `EmptySD3LatentImage`, `SaveImage`) is missing; verify PNG `(width, height)` when `expected_size` is provided; treat `not recipe.get("plate")` as auto-pick. *Rationale:* Fail loudly instead of submitting unpatched graphs or reusing wrong-aspect stills. *Rejected:* Silent best-effort patching.
- **Q3 — Side-series negation, aspect ratio & pitch fields:** Rewrite `stand_side`, `lean_side`, `all_fours_side`, and `standing_3q` positively (zero `"no back arch"` / `"NO arm..."` negation); add per-posture `width`/`height` (`1216x832` for `lean_side`, `all_fours_side`, and `all_fours_side3q`; `832x1216` for `stand_side` and `standing_3q`) plus optional `--lora-strength`/`--width`/`--height` overrides; keep `pitch_deg` synced with prompt angle text while adding explicit `target_pitch_deg`, `pitch_measured: null`, and `pitch_source: "declared_prompt_target_unmeasured"`; qualify `.101 ADR-0030`. *Rationale:* Addresses distorted/cropped limbs while keeping existing unreviewed manifests untouched. *Rejected:* Auto-re-rendering PNGs (GPU hard stop).
- **Q4 — `eliza_ibarra` exclusion & `rly_atlas_bust_refs.py` hardening:** Add structured `"excluded": ["eliza_ibarra"]` in the Veil catalog at D:\.135_Veil_RLY\cast\registries\atlas_bust_references.json (and bump `updated` to `2026-12-23`); enforce `excluded` across `primary`, `backup`, and `starter_plates[].slug`; enforce uniqueness (`cell`, `id`, `staged_name`), cell-plate slug parity, `bra_band`/`cup_letter` vs `cell`, `rly_still` shape/existence, both tissue fields when present, and structured `unreadable_profile` findings on `OSError`/`JSONDecodeError`. *Rationale:* Turns `d3789ca` policy into a machine-enforced gate. *Rejected:* Prose-only policy.
- **Q5 — `sanitize_appearance_clause()` word boundaries:** Replace substring checks with a compiled word-boundary regex and make `is_trigger_only_clause()` case-insensitive. *Rationale:* Prevents false stripping of words like `"glasses"` / `"classic"`. *Rejected:* Keeping raw substring checks.
- **Q6 — `audit_adrs.py` `.sql` & README status parity:** Extend `ARTIFACT_RE` to include `.sql` and check that each ADR's `docs/adr/README.md` row contains its normalized status word. *Rationale:* Closes silent drift between ADR headers and index table. *Rejected:* Substring-only filename check.
- **Q7 — `0034`/`0035` status & GPU renders:** Keep `0034` and `0035` as `Status: Proposed` (human HITL review still open) and run zero GPU renders. *Rationale:* Hard stop respected. *Rejected:* Auto-accepting unreviewed visual gates or spending GPU unasked.

## Wave Plan (Disjoint File Ownership)

- **Wave 1 (parallel):**
  - **1A:** `scripts/rly_bust_render_kernel.py`, `scripts/hub_tests/test_rly_bust_render_kernel.py`
  - **1B:** D:\.135_Veil_RLY\scripts\rly_atlas_bust_refs.py, D:\.135_Veil_RLY\tests\test_rly_atlas_bust_refs.py
  - **1C:** `scripts/audit_adrs.py`, `scripts/hub_tests/test_audit_adrs.py`
- **Wave 2 (serial after 1A):**
  - `scripts/rly_bust_baseline.py`, `scripts/rly_bust_round2.py`, `scripts/rly_bust_angles.py`, `scripts/rly_bust_side_series.py` + matching `scripts/hub_tests/test_rly_bust_*.py`
- **Merge owner (parent):** Veil catalog D:\.135_Veil_RLY\cast\registries\atlas_bust_references.json and D:\.135_Veil_RLY atlas bust notes, `docs/adr/0035-*.md`, `docs/adr/0041-*.md`, `docs/adr/0042-*.md`, `docs/adr/README.md`.

## Validation

- All 7 hub test files listed in header pass on CPU (`ComfyUI-Art\.venv`).
- `python scripts/rly_atlas_bust_refs.py validate --no-workstation` clean.
- `python scripts/audit_generation_boundary.py --strict` clean.
- `python scripts/audit_adrs.py --strict` exit 0 (only `0034`/`0035` `proposed_unsettled` warnings expected).
- `git diff --check` clean; zero live DB/profile/media mutations.
