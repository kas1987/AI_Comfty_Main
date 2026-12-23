# Atlas bust references for RLY

CUI runbook, 2026-12-23. The roster lives in
[`atlas_bust_references.json`](atlas_bust_references.json). Decision:
[`docs/adr/0031-rly-atlas-bust-reference-compare.md`](../adr/0031-rly-atlas-bust-reference-compare.md).

Atlas already chose natural characters for declared band and cup. This hub
uses those plates as visual baselines while adult RLY cards move toward a
full C or D. Measurement math stays on Atlas.

## What is ready

| Need | Ready now? | Where |
|---|---|---|
| Declared band, cup, natural tissue | Yes | Atlas `CHARACTER_PROFILE.v2.json` |
| Visual comparison plates | Starter set only | catalog `starter_plates` |
| CBA shortlist | Yes, all 6 primaries | `metadata/derived/cba_anchor_shortlist_v1.csv` (verified 2026-12-23) |
| Body locks | No | `CHARACTER_LOCKS.json` absent on the C/D primaries |
| Stage 1 mathematical baseline | No | no Stage 1 verdict on disk |

`lane_review/Ptosis` is an ungraded pool. Do not open that folder and treat
the first file as a C or D lock. `eufrat` now has `lane_review/` (`Act`,
`Face`, `Ptosis` with 128 files as of 2026-12-23); that folder is still
ungraded.

## Commands

```text
python scripts/rly_atlas_bust_refs.py census
python scripts/rly_atlas_bust_refs.py validate
python scripts/rly_atlas_bust_refs.py stage
```

`stage` copies the starter plates and the latest Aspen lab still into
`ComfyUI-Art/input/`. LoadImage lists that folder root. Those copies stay
untracked.

## Compare

1. Run the bust shelf lab and keep one adult RLY still.
2. Stage the Atlas plates.
3. Open `Bench/RLY/RLY_Bust_Ref_Compare.json`.
4. Put the RLY still on the left LoadImage and a 34C or 34D plate on the right.
5. Score size, hang, pole, and IMF by eye against that declared cell.

Do not name the performer in the RLY prompt. Do not write the generated
still into an Atlas gallery.

## Cells for the first RLY pass

Use natural C and D only.

| Cell | Primary | Why it is on the roster |
|---|---|---|
| 32C | `rahyndee_james` | smaller band, full C (`eliza_ibarra` excluded from primary and new training sets) |
| 32D | `whitney_westgate` | smaller band, full D |
| 34C | `gloria_sol` | mid band, full C; Gate 0 `single_era_natural` |
| 34D | `lolly_gartner` | mid band, full D; CBA shortlist on disk with the other five primaries |
| 36C | `eufrat` | larger band, full C |
| 36D | `marry_queen` | larger band, full D |

RLY profiles currently write bust `36-38` with no band. That inch range is
not a cup. Compare against a declared cell, then decide the card.

## After the eye pass

If a keeper still needs mathematical evidence, send it to Atlas CBA. Wait
for Stage 1 before treating any reading as a baseline. This repo still
does not compute the reading.
