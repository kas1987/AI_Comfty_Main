# Host bust prompting

Working notes, 2026-12-21. Not a graded lock. Identity lock, first-run
prompt, and Veil body stay where ADR 0030 put them. This file is how a
large natural hang is asked for on Krea 2 and MOSS-Image.

Hang only reads when the pose can show it: lean, pigeon, all-fours, or a
side camera. Sit, kneel, and cowgirl stay high even when the sentence is
right.

## Shared rule

When a shape LoRA or size slider is loaded, trigger it and let the file
do the work. Keep size wording plain. A stack of `huge`, `very large`,
`heavy`, and a high slider overshoots into a round, high chest.

Size and hang are separate. A sag LoRA can drop a modest chest. It does
not by itself lock large. If the cell needs volume, use one plain size
word or a low slider. Add the second only if the first comes in small.

## Krea 2

Official Krea 2 was trained on long natural-language captions and then
safety-tuned. It was not trained as a saggy-bust specialist. Community
size and sag LoRAs exist because prompt-only size often collapses to a
firm, average chest.

Prompt-only house sentence, scored on this shelf:

`Her large natural breasts rest heavy, wider than they are tall, fuller along the lower curve.`

`BreastSlider-KREA2` stays near **0.55–0.60**. **1.0** goes round and
softens the waist. Leave the slider off when the sentence already lands.
When the slider is on, drop the loud size words.

## MOSS-Image

Official MOSS-Image is a 5B text-and-layout model. The technical report
publishes no bust-shape target. SFT's dataset is unpublished. Moss wants
a short sentence. Pasting a Krea 2 paragraph scored softer on 2026-12-19
(`lap` 487.9 verbatim vs 584.2 concise on Dirty-Moss V3, seed 20261310).

Dirty-Moss V3 is the keeper host. On that same seed, pigeon lean, no
slider, this line already produced a large natural hang:

`Her natural breasts are full along the lower curve.`

GonzaLomo MOSS v1.2 DMD on the same prompt stayed higher and rounder.
An Adeline identity still with no bust clause stayed modest. Leave the
negative empty. The official `nsfw` negative can suppress the anatomy
the positive just asked for.

`breast_size_slider-moss-v1` is the size slider already on the shelf.
The author range for a clothed woman is about **-5 to 10**. The local
smoke at **+4.0** was a loud test, not a lock. Start well below that
when the sentence is short on size.

## Downloads, not on the shelf

These files were in Downloads on 2026-12-21 and have not been scored.
Try them one at a time on Dirty-Moss V3, trigger only, same seed,
side-hang cell.

| File | Role | Trigger |
|---|---|---|
| `sagging-moss-v1.1.safetensors` | NoelleKFC moss-v1.1 | `sagging breasts`, `breasts apart` |
| `GravitySliderMoss-R6-x2.safetensors` | Maruhashi MOSS-image fixed file | `breasts`. Positive weight adds sag |
| `MOSS%20-%20Naturally%20Sagging%20Breasts%20v2.safetensors` | kermitfrog v2, 141.86 MB | No trigger required. Training sentence: `She has naturally sagging breasts.` Rename off `%20` before it joins the shelf |
| `GravitySliderIXL-G9-x2.safetensors` | Illustrious IXL v2 | Leave this file off Moss |

Other public shape files, also not on disk: Moss Natural Breasts
(weight 0.8–1.0, size stays in the prompt) and Downturned Breasts Moss.

## Still open

No adult A/B has scored trigger-only against a plain size word against a
low slider. Until that pass, repeatable body and host stay unlocked.
The Krea 2 sandbox for that pass is
[`bust_shelf_lab.md`](bust_shelf_lab.md) and
`Bench/RLY/RLY_Bust_Shelf_XY_Lab.json`.
