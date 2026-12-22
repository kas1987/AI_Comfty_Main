# RLY bust baseline

Working notes, 2026-12-21. One shared prompt, batches of 10 adult cards.
The ledger records what the author card already said, then what this
recipe actually rendered.

JSON under [`bust_baseline/`](bust_baseline/) is the source of truth. The
SQLite projection is `.80_DBs/rly_bust_baseline/rly_bust_baseline.db`.

## Shared recipe

[`bust_baseline/recipe.json`](bust_baseline/recipe.json) pins Lomo v50 FP8,
seed 104100, euler / simple / 12 steps / CFG 1, lean front, head to navel.
Tools stay off. The house sentence is the only bust ask:

`Her large natural breasts rest heavy, wider than they are tall, fuller along the lower curve.`

The subject line is the Aspen lab prompt with only the trigger swapped.
The author body clause stays off, so a small-bust card and a large-bust
card see the same bust sentence.

Under-21 cards are archived and stay out of the baseline batches.

## What the author cards actually have

Measured 2026-12-21 on the 82 shelf cards:

- bust size class: 41 small, 19 medium, 18 large, 4 missing
- hang: 78 `natural_teardrop`, 4 missing
- cup: 0 cards
- band: 0 cards

Cup stays null until a card actually has one. Size class is not a cup.

## Shared face across the lineup

The author-card VLM face pass already measured this. On the 78 active
adult cards, 74 have `face.vlm_qualitative`: oval face, almond eyes, high
cheekbones, and full lips. Jaw is soft on 72 of those 74. The four cards
without that pass are Chelsea, Cora, Raegan, and Steph.

Identity on a baseline still is hair, eye color, skin, and any card-only
mark. A shared oval face or almond eye shape is the RLY house face. It is
not an identity miss.

## Commands

```text
python scripts/rly_bust_baseline.py emit-roster
python scripts/rly_bust_baseline.py render --batch batch_01
python scripts/rly_bust_baseline.py build-db
python scripts/rly_bust_baseline.py validate
python scripts/rly_bust_baseline.py show --batch batch_01
```

Stills land under
`D:\.121_Studio_Media\.01_StudioShoot\rly_bust_baseline\`.

## Batch 01 slice

Rendered 2026-12-21 on the first 10 active adult cards, same Aspen lab
prompt, seed 104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Adeline | small | large | larger | holds |
| Alessia | large | large | held | holds |
| Amara | medium | large | larger | miss |
| Amelia | small | large | larger | holds |
| Annika | medium | large | larger | holds |
| Asha | large | large | held | partial |
| Aspen | small | large | larger | holds |
| Bea | small | large | larger | holds |
| Briana | large | large | held | miss |
| Bristol | small | large | larger | miss |

The shared prompt moved every card in this batch to a large natural hang.
Cup stays unscored: no card has a band. Three identity misses are Amara,
Briana, and Bristol.

## Batch 02 slice

Rendered 2026-12-22 on Carla through Esha, same Aspen lab prompt, seed
104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Carla | small | large | larger | holds |
| Carolina | small | large | larger | miss |
| Charlie | medium | large | larger | holds |
| Chelsea | missing | large | unscored | miss |
| Chloe | medium | large | larger | miss |
| Christine | small | large | larger | miss |
| Cora | missing | large | unscored | miss |
| Daxia | small | large | larger | partial |
| Emersyn | small | large | larger | partial |
| Esha | medium | large | larger | holds |

The shared prompt again moved every scored card to a large natural hang.
Identity misses are hair or eye-color drift, plus Chelsea and Cora against
their Civitai previews. Face shape is not used as a miss.

## Batch 03 slice

Rendered 2026-12-22 on Esme through Haley, same Aspen lab prompt, seed
104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Esme | large | large | held | holds |
| Evelina | medium | large | larger | partial |
| Fallon | small | large | larger | holds |
| Farrah | small | large | larger | miss |
| Finlay | small | large | larger | holds |
| Fiona | large | large | held | holds |
| Freya | small | large | larger | partial |
| Gabbie | small | large | larger | holds |
| Genoveva | small | large | larger | partial |
| Haley | large | large | held | holds |

Same large natural hang. Farrah is the hair miss. Evelina, Freya, and
Genoveva landed light brown against a blonde card.

## Batch 04 slice

Rendered 2026-12-22 on Helena through Layla, same Aspen lab prompt, seed
104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Helena | large | large | held | partial |
| Helga | small | large | larger | partial |
| Irena | small | large | larger | holds |
| Jada | small | large | larger | miss |
| Jessi | small | large | larger | partial |
| Kat | small | large | larger | miss |
| Kendall | large | large | held | miss |
| Khaira | medium | large | larger | holds |
| Kiana | large | large | held | holds |
| Layla | large | large | held | miss |

Same large natural hang. Hair misses are Jada, Kat, Kendall, and Layla.

## Batch 05 slice

Rendered 2026-12-22 on Leona through Nevaeh, same Aspen lab prompt, seed
104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Leona | medium | large | larger | holds |
| Luna | medium | large | larger | holds |
| Mabel | small | large | larger | partial |
| Marin | small | large | larger | partial |
| Marisol | small | large | larger | holds |
| Marley | medium | large | larger | partial |
| Melanie | medium | large | larger | miss |
| Nairne | small | large | larger | holds |
| Nell | small | large | larger | partial |
| Nevaeh | large | large | held | miss |

Same large natural hang. Melanie missed blonde/green. Nevaeh missed dark
skin and black hair.

## Batch 06 slice

Rendered 2026-12-22 on Noelle through Sable, same Aspen lab prompt, seed
104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Noelle | medium | large | larger | miss |
| Paige | medium | large | larger | partial |
| Phoenix | large | large | held | miss |
| Qingyi | small | large | larger | holds |
| Raegan | — | large | — | miss |
| Raquel | medium | large | larger | holds |
| Rayven | small | large | larger | holds |
| Rowan | small | large | larger | partial |
| Roxy | medium | large | larger | holds |
| Sable | small | large | larger | miss |

Same large natural hang. Raegan has no author VLM pass; the Civitai
preview is the likeness check. Sable missed the dyed hair.

## Batch 07 slice

Rendered 2026-12-22 on Sam through Tanya, same Aspen lab prompt, seed
104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Sam | large | large | held | holds |
| Shiloh | medium | large | larger | holds |
| Sienna | large | large | held | holds |
| Skye | large | large | held | holds |
| Sloan | large | large | held | partial |
| Solana | small | large | larger | holds |
| Soleil | large | large | held | miss |
| Starr | small | large | larger | partial |
| Steph | — | large | — | holds |
| Tanya | small | large | larger | holds |

Same large natural hang. Soleil missed blonde/green. Steph has no author
VLM pass; the Civitai preview is the likeness check.

## Batch 08 slice

Rendered 2026-12-22 on Taryn through Zoe, same Aspen lab prompt, seed
104100, tools off. Eye reads are unreviewed.

| Slug | Author size | Baseline size | Size delta | Identity |
|---|---|---|---|---|
| Taryn | small | large | larger | holds |
| Tessa | small | large | larger | partial |
| Trinity | medium | large | larger | miss |
| Trish | small | large | larger | holds |
| Valeria | small | large | larger | holds |
| Xara | small | large | larger | miss |
| Yelena | small | large | larger | holds |
| Zoe | large | large | held | partial |

Same large natural hang. Trinity missed black hair. Xara missed red hair.

## Roster complete

All 78 active adult cards are rendered on the shared Aspen lab prompt,
seed 104100, tools off. Eye reads stay unreviewed.

- size read: 78 large
- size delta: 56 larger, 18 held, 4 unscored (Chelsea, Cora, Raegan, Steph have no author size class)
- hang: 68 mild, 10 loud
- identity: 37 holds, 19 partial, 22 miss
- IMF: visible on every scored still

The shared sentence moved every small and medium card up to large. Author
large cards held. Identity misses are mostly hair color, plus a few eye
color and skin-tone drifts. Cup stays null.

## Eye read

After a batch renders, score each still by eye: identity, size, hang, IMF,
and a cup estimate if the cell can support one. Identity uses hair, eye
color, and skin. Do not mark a miss because the oval face or almond eyes
match the rest of the lineup. Record the delta against the author size
class. Leave `review_status` unreviewed until a human signs the row. This
repo does not compute the Atlas reading.
