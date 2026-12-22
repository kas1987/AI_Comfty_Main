# RLY bust shelf lab

Sandbox notes, 2026-12-21. Not a graded lock. Host wording stays in
[`host_bust_prompting.md`](host_bust_prompting.md). Identity lock and
first-run prompt stay where ADR 0030 put them.

Open
`ComfyUI-Art/user/default/workflows/Bench/RLY/RLY_Bust_Shelf_XY_Lab.json`.

The graph renders. It does not measure. Cup, hang, pole, and IMF readings
belong to Atlas and the `.102` calibration ledger. This hub only pins the
render recipe.

## Who this lab is for

The active roster is adult-only. Under-21 cards are archived. Default
subject is Aspen, age 23.

The intended Veil body is natural, large, at least a full C or D. That
target is still unlocked. This lab is the pass that scores prompting and
tools before any card is rewritten.

## What one run holds still

| Pin | Default |
|---|---|
| Host | Lomo v50 FP8, euler / simple / 12 steps / CFG 1 |
| Latent | 832×1216 |
| Seed | 104100, locked on the XY plot |
| Character | Aspen at 1.0 |
| Cell | `lean:front` — head fully in frame, top of head to navel, chest uncovered, clean background |
| Bust slot | house sentence on the style PromptSlot |
| X | `BreastSlider-KREA2` at 0 / 0.30 / 0.55 / 0.80 |
| Y | Retro Porn 70s hang LoRA at 0 / 0.40 / 0.80 |

A 4×3 grid is the first sandbox sheet. Change one pin per later sheet.

Hang only reads on lean, pigeon, all-fours, or a side camera. Sit, kneel,
and cowgirl stay high even when the sentence is right.

## Prompt recipes to swap

Keep size wording plain. Do not stack `huge`, `very large`, `heavy`, and a
high slider. Avoid `teardrop` on Krea 2; it tends to sit high and round.

Paste one recipe into the style slot, then re-run the same XY.

| Id | Ask | Sentence |
|---|---|---|
| `house` | scored hang sentence | Her large natural breasts rest heavy, wider than they are tall, fuller along the lower curve. |
| `c_plain` | full C, size only | Her breasts are a full C cup with natural weight. |
| `c_hang` | full C plus hang and IMF | Her full C-cup breasts rest with a natural hang, fuller along the lower curve, with a visible crease under each breast. |
| `d_plain` | full D, size only | Her breasts are a full D cup with natural weight. |
| `d_hang` | full D plus hang and IMF | Her full D-cup breasts rest heavy, wider than they are tall, fuller along the lower curve, with a visible crease under each breast. |
| `pole_side` | side pole read | Use `d_hang` or `c_hang`, and change the action slot to a lean side view with the anterior contour against a clean background. |

When the slider is on, drop the loud size words. If the house sentence
already lands, leave the slider at 0.

## How to score a cell

Score by eye first. Write the sheet next to the grid. Do not invent a
metric in this repo.

1. Identity still reads as the chosen card.
2. Size lands near the declared cup, not a round high chest.
3. Hang is visible in this cell: lower curve fuller, tissue sits with weight.
4. Upper and lower pole both read. Side cells are the pole authority.
5. IMF crease is visible when the framing includes it.
6. Waist and ribcage did not inflate with the chest.
7. Slider 0.80 or hang 0.80 did not go plastic.

A keeper cell is one a later character pass can repeat. A pretty still
that only works on Aspen is a note, not a lock.

## After the eye pass

Compare the keeper still with a declared Atlas C or D plate in
[`atlas_bust_references.md`](atlas_bust_references.md) and
`Bench/RLY/RLY_Bust_Ref_Compare.json`. Then send keeper stills to Atlas
for CBA / bust-gravity readings. The cell key must exist in the Atlas
`CELL_REGISTRY`. Declare the cup tier on that run or leave it absent. Do
not fall back to a mid-range default.

Calibration stills stay out of persona galleries and profile `image_file`
rows. This lab is a sandbox, not a cohort. A later calibration cohort
still needs a pinned run spec
(`python scripts/calibration_run_spec.py validate`).

## Process for fitting a character

1. Hold identity, pose, seed, and host still.
2. Sweep the prompt recipes with slider and hang LoRA at 0.
3. Keep the sentence that lands closest to full C or D with natural hang.
4. Re-run that sentence across the slider × hang grid.
5. Keep the lowest tool strength that holds size and hang without rounding
   the waist.
6. Repeat on `lean:side` before calling pole or IMF.
7. Only then try the same recipe on the next adult card.

Leave host, strength, and Veil body unlocked until that pass is written
down.
