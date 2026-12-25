# ADR 0035: Lean-side pole and IMF gate before locking any RLY Veil body

- **Status:** Accepted
- **Implementation:** Rendered 30/30 side-pole stills + 57/57 pure-side series (`scripts/rly_bust_round2.py` `side-pole-sweep`, `scripts/rly_bust_side_series.py`, `docs/rly/bust_shelf_lab.md`); individual card `review_status` remains `unreviewed` until card-level dual-view sign-off
- **Verified by:** `python scripts/rly_bust_round2.py status`, `python scripts/rly_atlas_bust_refs.py validate`, `python scripts/audit_adrs.py --strict`
- **Date:** 2026-12-21 (accepted 2026-12-24)
- **Decision owners:** User (HITL sign-off 2026-12-24); proposed during overnight orchestration 2026-12-21/22
- **Supersedes:** None

## Context

Round 1 (`lean:front`, 78/78 stills) shows whether size class shifts and
whether hang reads softly or loudly from the front, but front views alone
cannot verify anterior upper-pole vs lower-pole balance or reliably grade
IMF crease depth across body frames. In addition, the holistic roster review
recognizes that not every adult Veil character should be forced to the same
maximum bust volume: some benefit from scaling larger, some from staying
slightly smaller, and some from holding size while adjusting hang, pole,
and IMF.

## Decision

1. **Dual-view gate.** No adult RLY card moves from `intended` to `locked`
   Veil body (or adopts nonzero slider/hang LoRA strengths) until it passes
   both `lean:front` and `lean:side` eye reads.
2. **Five-recipe anchor sweep first.** Before sweeping all 78 cards, test
   `house`, `c_plain`, `c_hang`, `d_plain`, and `d_hang` on `lean:side`
   across six diverse `identity: yes` anchors (`aspen`, `alessia`, `amelia`,
   `esme`, `fiona`, `sienna`) with tools at `0.0`.
3. **Atlas plates remain visual baselines only.** Compare keeper stills
   against declared natural `32/34/36 x C/D` starter plates per
   the Veil cast ADR at D:\.135_Veil_RLY\docs\adr\0031-rly-atlas-bust-reference-compare.md. Do not compute
   bust metrics in this repository.
4. **Holistic per-character sizing.** Allow individualized targets
   (`scale_larger`, `slightly_smaller`, `hold_adjust_shape`) informed by
   frame, build, lifestyle, and author card — never a blind roster-wide
   size push.

## Consequences

- Prevents locking a high/round front-view false positive.
- Requires 30 anchor stills before expanding to the broader roster.

## Validation

- `python scripts/rly_bust_round2.py status`
- `python scripts/rly_atlas_bust_refs.py validate`
- `python scripts/audit_adrs.py --strict`

> **Evidence note (2026-12-23):** Round 2 `SIDE_ACTION` produced a backward-lean defect (flagged in Round 2 summary), and `docs/rly/bust_angles/SUMMARY.md` records the intermediate 38-still angle pass (`all_fours_side3q` + `standing_3q`). The 57/57 matched pure-side series (`docs/rly/bust_side_series/SUMMARY.md`) is the cleaner evidence lane, where `lean_side` (`0.505` / `49.0°` / `2.283`) outperformed bed `all_fours_side` (`0.447` / `30.9°` / `1.205`); ADR status is `Accepted` (2026-12-24, `30a158f`); individual card `review_status` remains `unreviewed` until card-level dual-view sign-off. Prompt negation, landscape framing, and nominal-vs-measured pitch fixes are tracked in `docs/adr/0042-rly-bust-kernel-manifest-hardening-and-side-framing.md`.
