# ADR 0002: Bust-gravity generation cells, framing anchors, and prompt targets

- **Status:** Proposed
- **Implementation:** Not started
- **Verified by:** `scripts/audit_adrs.py`, `scripts/check_knowledge.py`
- **Date:** 2026-12-19
- **Decision owners:** User + Agent (Gemini Math review, 2026-12-19)
- **Supersedes:** None

## Context

The 2026-12-19 Gemini Math review was captured as measurement decisions in the
sibling repository: `D:\.101_Persona_Metadata_Atlas\docs\adr\0028-bust-gravity-xyz-coordinate-contract-and-range-matrix.md`
through `0034-bust-gravity-scope-boundary-and-excluded-lanes.md`. ADR-0034
excludes ComfyUI graphs and the render spine from `.101` and says a genuine need
"becomes an ADR in the owning repository". The owner of the render spine is this
hub. This record is that counterpart for the generation lane: what a rendered
still must be so the extractor can read it.

Everything below is read from the calibration store the review itself cites,
`cui_realism_calibration.db`, as archived on 2026-12-19 at
`D:\.101_Persona_Metadata_Atlas\_archive\db_folder_cleanup_2026-12-19\ownerless-dbs\cui_realism_calibration.db`
(writer: `D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\cui_realism_calibration.py`).
The cohort `lusty_q4` is dated 2026-11-20: 4 runs, 16 stills (4 seeds each),
140 `still_calibration_metric` rows.

- `drop` medians per cell: `stand:side` 0.2295, `stand:front` 0.270,
  `lean:front` 0.353, `all-fours:side` 0.525 — drop grows with pitch as gravity
  expects, the shape `.101` ADR-0030 fits.
- `upper_slope_deg` is reliable on **2 of 16** stills (12 abstained; none in
  `all-fours:side`). The side-profile silhouette is the scarce reading.
- Front cells hold every `imf_umbilicus_tap` at `waist_not_in_frame` because the
  `front-cal` framing stops above the navel (recorded in `.102`
  `.70_NSFW_Pipeline/docs/adr/0006-bust-geometry-is-bucketed-by-pose.md`).
- Every run note reads: "No character profile, so cup and body type abstain.
  Medical priors were not seeded. Gallery image_file was not written."
- The `.101` `CELL_REGISTRY` names eight cells
  (`stand:front`, `stand:three-quarter`, `stand:side`, `lean:front`, `lean:side`,
  `all-fours:front`, `all-fours:side`, `sit:front`). With `sit` excluded from the
  compliance curve (`.101` ADR-0030) a view family carries three pitched
  postures. The 2026-11-20 cohort spans only two postures per family
  (`stand:side`/`all-fours:side`, `stand:front`/`lean:front`), so neither the v1
  three-point rule nor the v2 fit can claim compliance on it.

## Decision

1. **A calibration still is rendered in a cell that exists in the `.101`
   `CELL_REGISTRY`.** The run spec declares posture, view, framing, pitch
   degrees, and the seed list. Pitch comes from the declared map in `.101`
   ADR-0030: `stand` 0°, `lean` 30°, `all-fours` 90°; `sit` carries no pitch and
   is not a curve point. A free-form pose phrase that maps to no cell is not a
   calibration target.
2. **Render the pitched ladder of a view family.** Side: `stand:side`,
   `lean:side`, `all-fours:side`. Front: `stand:front`, `lean:front`,
   `all-fours:front`. `lean:side` and `all-fours:front` are the two cells the
   2026-11-20 cohort lacks. Each cell takes at least the policy
   `min_reliable_n` seeds (default 4, `.101` ADR-0031).
3. **Framing anchors are part of the cell, not a taste.**
   - Front cells frame chin to navel so `imf_to_umbilicus_ratio` — the TAP scale
     anchor, expected 0.50–0.70 (`.101` ADR-0028) — is inside the picture.
   - Side cells keep the anterior contour against clean background so
     `upper_slope_deg` is reliable on more than 2 of 4 seeds.
   - No forearm across the chest, hair off the anterior contour, garment
     coverage at or below 0.15 or bare, specular wash below the `.101`
     `specular_ratio` 0.100 ceiling, texture at or above the 250 Laplacian floor.

4. **Prompt vocabulary targets the gravity-compliant teardrop.** A standing
   natural slope inside the 32–48° band, a shelf above 55° as the non-target
   silhouette for a natural chest, and a drop that grows with pitch (leaning
   adds roughly 0.12 to drop; all-fours roughly 12–25° to upper slope for a
   compliant chest, `.101` ADR-0030). Wording that makes "natural" mean
   realistic or "augmented" mean fake is not a generation target: tissue origin
   is context, not a realism verdict (`.101` ADR-0033). An augmented chest
   renders the same X/Y/Z targets.
5. **Cup tier is a declared run input or absent.** A run spec may declare a
   target cup tier so the `.101` tier prior applies (AA-A-B, C-D, DD-E-F,
   FF-G-GG-H bands). A run that declares none carries no tier prior and never
   falls back to a mid-range default — the review's `balanced_cd` fallback is
   rejected (`.101` ADR-0028 item 4).
6. **Generated stills calibrate the extractor, never a person.** No character
   profile, no persona identity, no scraped measurements; the run note keeps
   "Gallery image_file was not written" (`.102` ADR-0001).

## Consequences

- Cohort definitions become a versioned run spec in the generation lane. The
  next cohort is the six-cell pitched ladder (24 stills at 4 seeds) instead of
  four cells, and `lean:side` / `all-fours:front` are rendered for the first time.
- `upper_slope_deg` and `imf_to_umbilicus_ratio` are the two metrics the framing
  change is meant to unlock; if the next cohort still abstains them the gap is
  in the extractor, not in the render, and that is now measurable.
- **Cross-repo dependency, recorded and not owned here:** `.101` ADR-0030 asks
  the compliance fit for at least 4 distinct posture points in one view family,
  while `CELL_REGISTRY` offers 3 pitched postures per family once `sit` is
  excluded. The fourth point must come from per-plate `pitch_deg` (measured per
  plate by `.102`'s `bust_taxonomy_analyzer.py`) or from `.101` revising the
  rule. The generation lane renders the three-posture ladder either way; it does
  not invent cells the contract cannot index.
- Rendering more cells is not measurement: no metric, threshold, or table is
  added in this repository (ADR 0004).

## Validation

- Existing gates: `python scripts/check_knowledge.py`,
  `python scripts/check_pytest.py --suite hub-scripts`,
  `python scripts/audit_adrs.py --strict`.
- The cohort figures above are a 2026-11-20 snapshot read read-only from the
  archived store on 2026-12-19; re-query `still_calibration_metric` before
  quoting them as current. The store returns to `.101\.80_DBs\` only by `.101`'s
  decision (ADR 0003).
- Planned hermetic test: a run-spec validator rejects a cell key absent from the
  declared cell table and a pitched cell with no declared pitch degrees.

