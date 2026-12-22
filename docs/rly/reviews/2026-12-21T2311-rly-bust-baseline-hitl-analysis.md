# RLY bust-baseline HITL analysis

- **Measured:** 2026-12-21 23:11 EST
- **Reviewer:** Agent still pass (four two-batch reviewers) plus cross-team compare
- **Scope:** 78 active adult cards on the shared natural bust baseline
- **Status:** findings recorded; profiles still `review_status: unreviewed`
- **Sidecar:** [`docs/rly/analysis/passes/2026-12-21T2311-bust-eval.json`](../analysis/passes/2026-12-21T2311-bust-eval.json)

This pass follows ADR 0028 and ADR 0037. It does not rewrite profiles,
author cards, or `review_status`. Findings are historical metadata for
later per-character review.

## What was scored

Each baseline still used the house sentence:

`Her large natural breasts rest heavy, wider than they are tall, fuller along the lower curve.`

Visual hold is 1-5. Direction is `holds_baseline`, `larger_louder`,
`smaller_controlled`, or `stay_og`. After the still read, micro profile
and macro sister/desire data could shift the direction.

A second team already published holistic body hypotheses in
[`population_alignment.md`](../population_alignment.md):
`scale_larger`, `hold_adjust_shape`, `slightly_smaller`.

## Roster totals

| Pass | Larger | Hold | Smaller |
|---|---:|---:|---:|
| Still pass, after metadata | 8 `larger_louder` | 19 `holds_baseline` | 51 (`18` smaller + `33` stay OG) |
| Population alignment | 19 `scale_larger` | 24 `hold_adjust_shape` | 35 `slightly_smaller` |

Family agreement after folding `stay_og` with `smaller_controlled`: **39/78**.

The four still reviewers did not share one visual threshold. Batches 03-06
mostly scored the house hang as holding. Batches 01-02 and 07-08 mostly
scored the same hang as strained. Treat per-card rows as the evidence.

## Priority HITL queue

These 15 cards are the live disagreement: population `scale_larger` versus
still-pass `stay_og`.

Amelia, Aspen, Bea, Bristol, Carla, Christine, Finlay, Freya, Irena, Jada,
Marin, Nairne, Qingyi, Taryn, Yelena.

## Roster app review

The RLY HITL viewer (`apps/rly-hitl/`) reads live profiles and author plates.
Rust tests: 3 passed. Some author files named `.jpg` are MP4 clips.

- First plate is video on **28** adult cards.
- Later plates are video on Bea, Daxia, Melanie, Nairne, Skye, Tessa, Trish.
- Chelsea, Cora, Raegan, and Steph have no author plates.
- The viewer sniffs magic bytes, prefers the first still for the hero and
  roster thumb, and plays video plates in the contact sheet.
- The viewer does not yet show bust-baseline stills, population hypotheses,
  or the analysis history sidecars.

## Per-character table

| Slug | Age | Author | Hold | Visual | Final | Population | Cup | Agree |
|---|---:|---|---:|---|---|---|---|---|
| adeline | 25 | small | 4 | holds_baseline | stay_og | slightly_smaller | 32C | yes |
| alessia | 24 | large | 3 | smaller_controlled | holds_baseline | hold_adjust_shape | 34D | yes |
| amara | 23 | medium | 3 | smaller_controlled | smaller_controlled | hold_adjust_shape | 36D | no |
| amelia | 22 | small | 3 | smaller_controlled | stay_og | scale_larger | 34D | no |
| annika | 24 | medium | 4 | holds_baseline | smaller_controlled | hold_adjust_shape | 36D | no |
| asha | 22 | large | 3 | smaller_controlled | smaller_controlled | slightly_smaller | 32C | yes |
| aspen | 23 | small | 3 | smaller_controlled | stay_og | scale_larger | 36D | no |
| bea | 21 | small | 3 | smaller_controlled | stay_og | scale_larger | 34D | no |
| briana | 23 | large | 3 | smaller_controlled | holds_baseline | hold_adjust_shape | 34D | yes |
| bristol | 26 | small | 4 | holds_baseline | stay_og | scale_larger | 34D | no |
| carla | 24 | small | 3 | smaller_controlled | stay_og | scale_larger | 34D | no |
| carolina | 23 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| charlie | 24 | medium | 3 | smaller_controlled | smaller_controlled | hold_adjust_shape | 36D | no |
| chelsea | 24 | missing | 4 | holds_baseline | smaller_controlled | hold_adjust_shape | 32C | no |
| chloe | 23 | medium | 3 | smaller_controlled | smaller_controlled | hold_adjust_shape | 34D | no |
| christine | 22 | small | 3 | smaller_controlled | stay_og | scale_larger | 36D | no |
| cora | 24 | missing | 3 | smaller_controlled | smaller_controlled | hold_adjust_shape | 32C | no |
| daxia | 22 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| emersyn | 25 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 34C | yes |
| esha | 21 | medium | 4 | holds_baseline | stay_og | slightly_smaller | 30B | yes |
| esme | 24 | large | 3 | smaller_controlled | holds_baseline | hold_adjust_shape | 36D | yes |
| evelina | 24 | medium | 4 | holds_baseline | smaller_controlled | slightly_smaller | 34C | yes |
| fallon | 24 | small | 4 | larger_louder | larger_louder | scale_larger | 34D | yes |
| farrah | 22 | small | 4 | holds_baseline | larger_louder | scale_larger | 34D | yes |
| finlay | 24 | small | 3 | smaller_controlled | stay_og | scale_larger | 34D | no |
| fiona | 24 | large | 3 | smaller_controlled | holds_baseline | hold_adjust_shape | 34D | yes |
| freya | 24 | small | 4 | holds_baseline | stay_og | scale_larger | 36D | no |
| gabbie | 23 | small | 4 | holds_baseline | larger_louder | slightly_smaller | 30B | no |
| genoveva | 24 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| haley | 21 | large | 4 | holds_baseline | holds_baseline | slightly_smaller | 32C | no |
| helena | 24 | large | 4 | holds_baseline | larger_louder | hold_adjust_shape | 36D | no |
| helga | 23 | small | 4 | holds_baseline | stay_og | slightly_smaller | 34C | yes |
| irena | 24 | small | 4 | holds_baseline | stay_og | scale_larger | 34D | no |
| jada | 22 | small | 4 | holds_baseline | stay_og | scale_larger | 34D | no |
| jessi | 22 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| kat | 21 | small | 4 | holds_baseline | stay_og | slightly_smaller | 34C | yes |
| kendall | 21 | large | 4 | holds_baseline | holds_baseline | slightly_smaller | 34C | no |
| khaira | 23 | medium | 4 | holds_baseline | holds_baseline | hold_adjust_shape | 36D | yes |
| kiana | 21 | large | 4 | holds_baseline | holds_baseline | slightly_smaller | 32C | no |
| layla | 21 | large | 4 | holds_baseline | holds_baseline | hold_adjust_shape | 34D | yes |
| leona | 23 | medium | 4 | holds_baseline | holds_baseline | slightly_smaller | 30B | no |
| luna | 24 | medium | 4 | holds_baseline | holds_baseline | slightly_smaller | 32C | no |
| mabel | 24 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| marin | 22 | small | 4 | holds_baseline | stay_og | scale_larger | 34D | no |
| marisol | 25 | small | 5 | larger_louder | larger_louder | scale_larger | 36D | yes |
| marley | 23 | medium | 4 | holds_baseline | smaller_controlled | hold_adjust_shape | 34D | no |
| melanie | 22 | medium | 4 | holds_baseline | larger_louder | hold_adjust_shape | 34D | no |
| nairne | 21 | small | 3 | smaller_controlled | stay_og | scale_larger | 34D | no |
| nell | 23 | small | 4 | holds_baseline | stay_og | slightly_smaller | 32C | yes |
| nevaeh | 23 | large | 4 | holds_baseline | holds_baseline | hold_adjust_shape | 34D | yes |
| noelle | 24 | medium | 4 | holds_baseline | holds_baseline | slightly_smaller | 34C | no |
| paige | 22 | medium | 4 | holds_baseline | holds_baseline | slightly_smaller | 32C | no |
| phoenix | 23 | large | 4 | holds_baseline | holds_baseline | hold_adjust_shape | 36D | yes |
| qingyi | 23 | small | 3 | smaller_controlled | stay_og | scale_larger | 34D | no |
| raegan | 21 | missing | 4 | holds_baseline | holds_baseline | hold_adjust_shape | 32C | yes |
| raquel | 24 | medium | 4 | holds_baseline | smaller_controlled | hold_adjust_shape | 36D | no |
| rayven | 23 | small | 4 | holds_baseline | holds_baseline | slightly_smaller | 30B | no |
| rowan | 25 | small | 4 | holds_baseline | holds_baseline | slightly_smaller | 34C | no |
| roxy | 24 | medium | 4 | holds_baseline | larger_louder | hold_adjust_shape | 34D | no |
| sable | 22 | small | 4 | holds_baseline | larger_louder | scale_larger | 34D | yes |
| sam | 22 | large | 3 | smaller_controlled | smaller_controlled | slightly_smaller | 30B | yes |
| shiloh | 22 | medium | 3 | smaller_controlled | smaller_controlled | slightly_smaller | 34C | yes |
| sienna | 22 | large | 3 | smaller_controlled | smaller_controlled | slightly_smaller | 32C | yes |
| skye | 23 | large | 3 | smaller_controlled | smaller_controlled | hold_adjust_shape | 34D | no |
| sloan | 23 | large | 3 | smaller_controlled | smaller_controlled | slightly_smaller | 30B | yes |
| solana | 22 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| soleil | 24 | large | 4 | holds_baseline | holds_baseline | hold_adjust_shape | 36D | yes |
| starr | 27 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 32C | yes |
| steph | 24 | missing | 3 | smaller_controlled | smaller_controlled | hold_adjust_shape | 32C | no |
| tanya | 22 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 32C | yes |
| taryn | 23 | small | 3 | smaller_controlled | stay_og | scale_larger | 34D | no |
| tessa | 24 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| trinity | 26 | medium | 4 | holds_baseline | smaller_controlled | slightly_smaller | 34C | yes |
| trish | 23 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 34C | yes |
| valeria | 23 | small | 4 | holds_baseline | stay_og | slightly_smaller | 34C | yes |
| xara | 22 | small | 3 | smaller_controlled | stay_og | slightly_smaller | 30B | yes |
| yelena | 23 | small | 3 | smaller_controlled | stay_og | scale_larger | 36D | no |
| zoe | 24 | large | 3 | smaller_controlled | smaller_controlled | hold_adjust_shape | 34D | no |

## How to use this

Open the sidecar history for a card at
`docs/rly/analysis/characters/{slug}.json`. Keep `review_status`
unreviewed until a human signs the card.
