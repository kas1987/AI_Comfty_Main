# RLY skeleton-anchored band calibration v2

**Disclaimer:** Skeleton-anchored band/cup estimates in this pass are pre-HITL agent hypotheses to assist human review. Band stays locked to waist, ribcage, and frame. Cup volume does not grow the skeleton. They are NOT canon overwrites, NOT author card edits, and NOT Atlas Stage-1 mathematical measurements. The frozen v1 snapshot in docs/rly/population_alignment.json is unchanged.

- Schema: `rly.analysis_pass.v1`
- Pass: `2026-12-22T0045-band-skeleton-v2`
- Status: `estimated_hypothesis`
- Evidence source: `skeleton_band_v2_review`
- Atlas Stage-1: `False`
- Canon overwrite: `False`
- Author card edits: `False`
- Review status unchanged: `True`
- Active adult cards: `78`
- Frozen v1 snapshot: `docs/rly/population_alignment.json`

## Anatomical rule

Band stays locked to waist, ribcage, height, and frame. A fuller cup does
not grow the skeleton. A 25-inch waist pairs with a 30/32 band, not 36.

## Summary

- Cards whose band moved: **53** / 78
- Cards whose band held: **25**
- v1 cards with waist ≤ 25 in on a 36 band: **9**
- v2 cards with waist ≤ 25 in on a 30/32 band: **68** / 68

### Aspen

Aspen is 68 in with a 25 in waist and a curvy frame. Action stays `scale_larger`. v1 read **36D**; v2 reads **32D**.

### Band distribution v1 → v2

| Band | v1 count | v2 count | Delta |
| --- | --- | --- | --- |
| 30 | 14 | 18 | 4 |
| 32 | 14 | 60 | 46 |
| 34 | 36 | 0 | -36 |
| 36 | 14 | 0 | -14 |

### v1 estimated cup cell

| Value | Count |
| --- | --- |
| 34D | 25 |
| 30B | 14 |
| 32C | 14 |
| 36D | 14 |
| 34C | 11 |

### v2 estimated cup cell

| Value | Count |
| --- | --- |
| 32D | 39 |
| 32C | 21 |
| 30B | 18 |

## Petite and slim frames

These cards keep the smaller skeleton. Band follows waist, not cup volume.

| Slug | Frame | Ht | Waist | Action | v1 | v2 | Shifted |
| --- | --- | --- | --- | --- | --- | --- | --- |
| adeline | slim | 67 | 24 | slightly_smaller | 32C | 30B | yes |
| carolina | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| daxia | petite | 62 | 22 | slightly_smaller | 30B | 30B | no |
| esha | petite | 63 | 23 | slightly_smaller | 30B | 30B | no |
| gabbie | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| jessi | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| leona | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| mabel | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| rayven | petite | 63 | 23 | slightly_smaller | 30B | 30B | no |
| sam | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| sloan | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| solana | petite | 63 | 23 | slightly_smaller | 30B | 30B | no |
| tessa | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| valeria | slim | 68 | 24 | slightly_smaller | 34C | 30B | yes |
| xara | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |

## Cards whose band moved

| Slug | Frame | Ht | Waist | Action | v1 | v2 | Shifted |
| --- | --- | --- | --- | --- | --- | --- | --- |
| adeline | slim | 67 | 24 | slightly_smaller | 32C | 30B | yes |
| alessia | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| amara | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| amelia | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| annika | curvy | 69 | 26 | hold_adjust_shape | 36D | 32D | yes |
| asha | athletic | 64 | 24 | slightly_smaller | 32C | 30B | yes |
| aspen | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| bea | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| briana | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| bristol | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| carla | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| charlie | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| chloe | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| christine | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| emersyn | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| esme | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| evelina | tall_athletic | 69 | 26 | slightly_smaller | 34C | 32C | yes |
| fallon | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| farrah | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| finlay | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| fiona | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| freya | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| helena | curvy | 69 | 26 | hold_adjust_shape | 36D | 32D | yes |
| helga | tall_athletic | 69 | 26 | slightly_smaller | 34C | 32C | yes |
| irena | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| jada | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| kat | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| kendall | tall_athletic | 71 | 26 | slightly_smaller | 34C | 32C | yes |
| khaira | curvy | 70 | 26 | hold_adjust_shape | 36D | 32D | yes |
| layla | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| marin | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| marisol | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| marley | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| melanie | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| nairne | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| nevaeh | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| noelle | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| paige | athletic | 64 | 24 | slightly_smaller | 32C | 30B | yes |
| phoenix | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| qingyi | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| raquel | curvy | 70 | 26 | hold_adjust_shape | 36D | 32D | yes |
| rowan | tall_athletic | 69 | 26 | slightly_smaller | 34C | 32C | yes |
| roxy | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| sable | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| shiloh | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| skye | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| soleil | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| taryn | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| trinity | tall_athletic | 70 | 26 | slightly_smaller | 34C | 32C | yes |
| trish | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| valeria | slim | 68 | 24 | slightly_smaller | 34C | 30B | yes |
| yelena | curvy | 69 | 26 | scale_larger | 36D | 32D | yes |
| zoe | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |

## All 78 active adult cards

| Slug | Frame | Ht | Waist | Action | v1 | v2 | Shifted |
| --- | --- | --- | --- | --- | --- | --- | --- |
| adeline | slim | 67 | 24 | slightly_smaller | 32C | 30B | yes |
| alessia | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| amara | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| amelia | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| annika | curvy | 69 | 26 | hold_adjust_shape | 36D | 32D | yes |
| asha | athletic | 64 | 24 | slightly_smaller | 32C | 30B | yes |
| aspen | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| bea | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| briana | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| bristol | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| carla | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| carolina | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| charlie | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| chelsea | average | 65 | 25 | hold_adjust_shape | 32C | 32C | no |
| chloe | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| christine | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| cora | average | 67 | 25 | hold_adjust_shape | 32C | 32C | no |
| daxia | petite | 62 | 22 | slightly_smaller | 30B | 30B | no |
| emersyn | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| esha | petite | 63 | 23 | slightly_smaller | 30B | 30B | no |
| esme | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| evelina | tall_athletic | 69 | 26 | slightly_smaller | 34C | 32C | yes |
| fallon | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| farrah | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| finlay | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| fiona | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| freya | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| gabbie | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| genoveva | athletic | 62 | 23 | slightly_smaller | 30B | 30B | no |
| haley | athletic | 65 | 24 | slightly_smaller | 32C | 32C | no |
| helena | curvy | 69 | 26 | hold_adjust_shape | 36D | 32D | yes |
| helga | tall_athletic | 69 | 26 | slightly_smaller | 34C | 32C | yes |
| irena | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| jada | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| jessi | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| kat | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| kendall | tall_athletic | 71 | 26 | slightly_smaller | 34C | 32C | yes |
| khaira | curvy | 70 | 26 | hold_adjust_shape | 36D | 32D | yes |
| kiana | athletic | 65 | 24 | slightly_smaller | 32C | 32C | no |
| layla | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| leona | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| luna | athletic | 67 | 25 | slightly_smaller | 32C | 32C | no |
| mabel | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| marin | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| marisol | curvy | 68 | 25 | scale_larger | 36D | 32D | yes |
| marley | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| melanie | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| nairne | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| nell | athletic | 65 | 24 | slightly_smaller | 32C | 32C | no |
| nevaeh | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| noelle | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| paige | athletic | 64 | 24 | slightly_smaller | 32C | 30B | yes |
| phoenix | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| qingyi | curvy | 65 | 24 | scale_larger | 34D | 32D | yes |
| raegan | average | 65 | 25 | hold_adjust_shape | 32C | 32C | no |
| raquel | curvy | 70 | 26 | hold_adjust_shape | 36D | 32D | yes |
| rayven | petite | 63 | 23 | slightly_smaller | 30B | 30B | no |
| rowan | tall_athletic | 69 | 26 | slightly_smaller | 34C | 32C | yes |
| roxy | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
| sable | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| sam | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| shiloh | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| sienna | athletic | 67 | 25 | slightly_smaller | 32C | 32C | no |
| skye | curvy | 65 | 24 | hold_adjust_shape | 34D | 32D | yes |
| sloan | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| solana | petite | 63 | 23 | slightly_smaller | 30B | 30B | no |
| soleil | curvy | 68 | 25 | hold_adjust_shape | 36D | 32D | yes |
| starr | athletic | 67 | 25 | slightly_smaller | 32C | 32C | no |
| steph | average | 65 | 25 | hold_adjust_shape | 32C | 32C | no |
| tanya | athletic | 67 | 25 | slightly_smaller | 32C | 32C | no |
| taryn | curvy | 67 | 25 | scale_larger | 34D | 32D | yes |
| tessa | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| trinity | tall_athletic | 70 | 26 | slightly_smaller | 34C | 32C | yes |
| trish | tall_athletic | 68 | 25 | slightly_smaller | 34C | 32C | yes |
| valeria | slim | 68 | 24 | slightly_smaller | 34C | 30B | yes |
| xara | petite | 64 | 23 | slightly_smaller | 30B | 30B | no |
| yelena | curvy | 69 | 26 | scale_larger | 36D | 32D | yes |
| zoe | curvy | 67 | 25 | hold_adjust_shape | 34D | 32D | yes |
