# ADR 0031: RLY bust alignment compares against Atlas band and cup references

- **Status:** Accepted
- **Implementation:** Done (`docs/rly/atlas_bust_references.json`, `scripts/rly_atlas_bust_refs.py`, `ComfyUI-Art/user/default/workflows/Bench/RLY/RLY_Bust_Ref_Compare.json`)
- **Verified by:** `python scripts/rly_atlas_bust_refs.py validate`, `pytest scripts/hub_tests/test_rly_atlas_bust_refs.py`, `python scripts/audit_generation_boundary.py --strict`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-22
- **Decision owners:** User + Agent
- **Supersedes:** None

## Context

Adult RLY cards are being aligned toward a natural full C or D. The bust
shelf lab can sweep prompting and tools, but an eye score with no outside
plate is a taste note. Atlas already chose natural band-and-cup reference
characters and, for `lolly_gartner`, a CBA shortlist.

Measured 2026-12-22 on this workstation:

- The six natural C/D primary profiles still declare the catalog band and cup.
- `CHARACTER_LOCKS.json` and `body_lock` folders were absent on those primaries.
- `lane_review/Ptosis` is an ungraded pool. First plates included clothed,
  rear, and held tissue.
- CPU-wave ledger keepers existed for `lolly_gartner` (416 keepers / 422 rows).
  Other checked C/D primaries had zero keepers.
- Stage 1 verdict files were absent. Human labels held one `lolly_gartner` reject.

> **Roster note (2026-12-23):** commit `d3789ca` promoted `rahyndee_james` to 32C primary and excluded `eliza_ibarra` from primary and new training sets. The 2026-12-22 census above is the historical snapshot from the original decision date.

ADR 0004 keeps measurement math on `.101`. This hub may name declared band
and cup, stage plates, and render a comparison sheet. It may not compute a
bust metric or copy a sibling threshold.

## Decision

1. **This hub owns the RLY comparison roster.** `docs/rly/atlas_bust_references.json`
   names the natural `32/34/36 × C/D` primaries and the starter plates used
   for visual comparison.
2. **Atlas remains the measurement owner.** Declared `bra_band`, `cup_letter`,
   and tissue are read from `CHARACTER_PROFILE.v2.json`. CBA overlays, Stage 1,
   and body locks stay on Atlas. A missing Stage 1 verdict means mathematical
   evidence is not ready; visual comparison may still proceed.
3. **References are baselines, not identity targets.** An RLY still is compared
   with a declared cell. The prompt does not name the performer, and the still
   is not written into a persona gallery.
4. **Starter plates are named files, not a folder dump.** `lane_review/Ptosis`
   is not a lock. A plate enters the compare graph only after it is listed in
   the catalog.
5. **The compare graph lives in `Bench/RLY/`.** It stitches one RLY still
   against one staged Atlas plate. It does not grade the pair.

## Consequences

- The bust shelf lab can finish an eye pass against a 34C or 34D plate
  without waiting for the full Atlas scaffold wave.
- A later Stage 1 pass can add mathematical evidence without moving the
  roster out of this repo.
- Enhanced Atlas cells stay off this roster. RLY Veil tissue is natural.

## Validation

- `python scripts/rly_atlas_bust_refs.py validate`
- `pytest scripts/hub_tests/test_rly_atlas_bust_refs.py`
- `python scripts/audit_generation_boundary.py --strict`
- `python scripts/audit_adrs.py --strict`
