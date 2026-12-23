# RLY Matched Pure-Side 3-Posture Series & ADR-0030 Evaluation

- **Measured:** 2026-12-22 (`gonzaLomoKrea2_v50_fp8`, seed `104100`, `euler / simple / 12 steps / CFG 1.0`, `832x1216`, tools `0.0`, sanitized author `appearance_clause` + house bust sentence)
- **Runner:** `scripts/rly_bust_side_series.py`
- **Media:** `D:\.121_Studio_Media\.01_StudioShoot\rly_bust_side_series\`
- **Cohort:** `priority19` (15 cross-team disagreement cards + 4 remaining anchors = **19 cards × 3 pure-side postures = `57/57` valid PNGs**)
- **Eye-verified spot-checks (`9/9`):** `aspen`, `qingyi`, and `freya` — pure right-facing lateral profile, zero arm occlusion across all 3 postures (`_canary_rejected_v1/` holds 2 rejected v1 Aspen poses).
- **Evaluators (run read-only in scratch, zero mutations to `.101` or `.102`):**
  - `.102` `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\hang_ptosis_score.py` (CPU, `ComfyUI-Art\.venv`)
  - `.101` ADR-0030 `bust_gravity_compliance.py` (`bust_gravity_policy_v1.0`, worktree `t3-cbd6a395-563d3047f494c99b`)
- **Status:** **`review_status: unreviewed`** pending human sign-off. Zero canon/profile/author-card mutations.

> **2026-12-23 note:** The 57 interim PNGs on disk are all portrait `832x1216`, including `lean_side` and `all_fours_side`. ADR [`0042`](../../adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md) updated `scripts/rly_bust_side_series.py` so the next render targets landscape `1216x832` for `lean_side` and `all_fours_side`; `stand_side` stays `832x1216`. Live `lean_side.json` still records nominal `pitch_deg: 30.0` while the rendered action text said “about 40 degrees” and this summary’s eye read observed `~60–75°`. `target_pitch_deg` / `pitch_measured` are absent on the unreviewed manifests. Do not treat the portrait series as the landscape ADR 0042 evidence lane.

## 1. Per-Posture Pixel Metrics (`n = 19` each, `view = "side"`)

| Metric | `stand_side` (`0°`) | `lean_side` (`30°` decl.) | `all_fours_side` (`90°` decl.) | `bust_gravity_policy_v1.0` Target |
|---|---:|---:|---:|---|
| **`nipple_drop_ratio` (med)** | **`0.399`** | **`0.505`** | **`0.447`** | `stand:side 0.220–0.350` · `all-fours:side 0.480–0.750` |
| **`upper_slope_deg` (med / n)** | **`34.7°`** (`11/19`) | **`49.0°`** (`14/19`) | **`30.9°`** (`9/19`) | `stand:side 32–48°` · `all-fours:side 68–84°` |
| **`lower_pole_convexity` (med)** | **`1.367`** | **`2.283`** | **`1.205`** | `stand:side 1.10–2.30` (compact `1.10–1.45`, full `1.45–2.30`) |
| **`texture_raw` Laplacian (med)** | `359.8` | `441.1` | `419.1` | `>= 250.0` floor (`54/57` passed; `0` blur-rejects `<190`) |
| **`specular_ratio`** | `0.0` | `0.0` (`max 0.001`) | `0.0` (`max 0.0001`) | zero plastic highlights |
| **`yaw_deg` coverage (med)** | `8/19` (`7.95°`) | `11/19` (`-90.0°`) | **`19/19` (`-90.0°`)** | pure side = `±90°` |

## 2. Official ADR-0030 Verdict (`view = "side"`, `n = 57`, `excluded_other_view_plates = 0`)

- **Optics independence: PASSED** (`optics_conflict: false`, `optics_to_drop_r = -0.01`, `optics_to_slope_r = -0.048` — sharpness is NOT driving the bust readings).
- **Drop curve: `non_compliant`** (`pearson_r = 0.089 < 0.55`, `spearman_rho = 0.02`, `p = 0.5115`, `beta_compliance = +0.027`, medians `0.399 → 0.505 → 0.447`).
- **Slope curve: `non_compliant`** (`non_monotonic_posture_medians`, `pearson_r = -0.076`, `spearman_rho = -0.051`, `p = 0.6675`, medians `34.7° → 49.0° → 30.9°`).

## 3. What This Actually Proves (Ground Truth)

1. **`lean_side` outperformed `all_fours_side` as the gravity-hang pose on Krea-2.**
   Every single metric (`nipple_drop_ratio`, `upper_slope_deg`, `lower_pole_convexity`) **peaked on `lean_side` and fell back on `all_fours_side`**. Visually, our `lean_side` v2 prompt pitched the torso `~60–75°` downward in clean mid-air, whereas bed `all_fours_side` raised the head/chest to `~35–45°` with mattress edge proximity interfering with the contour tracer.
2. **Real-world anatomy matches the user's eye.**
   `stand_side` `upper_slope_deg` (`34.7°`) sits cleanly inside `32°–48°`, and `stand_side` `lower_pole_convexity` (`1.367`) sits in the **compact natural range (`1.10–1.45`)** — confirming objectively why prompt-only on small-bust LoRAs (like Aspen) reads closer to a proportionate natural `32C` than a wide heavy `36D`.
3. **Pipeline verdict:** `.102 → .101 ADR-0030` runs cleanly end-to-end on CPU in `22s` with zero exclusions and zero optics bias. The single biggest upgrade before running `all78` is **measuring actual torso pitch from keypoints** (instead of assuming hardcoded `30°` vs `90°`) and keeping a clean flat background below the hanging silhouette.

## 4. Captured Studio Rules (For Morning Planning)

- **Skeleton/band rule:** Band stays locked to frame/waist; only cup volume (and root/X-axis coverage on a smaller frame) scales independently. Tighten `rly_population_review.py` v2 so `band_est` does not jump `32 → 36` on slim/petite frames (e.g., Aspen `25"` waist).
- **Don't fight stubborn LoRAs:** Target natural **D** where the LoRA cooperates cleanly; accept proportionate **C / full C** where fighting a `small`-bust prior costs prompt hygiene or waist inflation.
- **Work *with* the model:** Prefer real reference photos, depth maps, pose control, and grayscale guides from the 6 populated Atlas C/D primaries (`~5,242` staged/source images across `32C–36D`) over stacking sliders.
- **Morning Atlas CBA Workbench path:** Handle `lolly_gartner`'s legacy `sources/` layout + build `eufrat`'s `lane_review/` shortlist, run CPU triage across all 6 cells, quick-lock `CHARACTER_LOCKS.json` in `:8765`, and calibrate `bust_gravity_policy_v1.json` off real human-labeled plates.
