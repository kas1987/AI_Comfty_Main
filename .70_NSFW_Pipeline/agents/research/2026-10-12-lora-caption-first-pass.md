# Character LoRA captions — first pass for Pony / SDXL (Kohya)

**Date:** 2026-10-12
**Question:** What should a first-pass tag record so a human can write a Kohya caption for an adult **character-identity** LoRA on CyberRealistic Pony (SDXL)? Short Danbooru/WD14 line, or a multi-wave VLM taxonomy?
**Scope:** Character identity only. Not an act LoRA and not a style LoRA.
**Local decisions this note does not overturn:** captions start `{trigger}, 1girl`; face, hair color, and eyes stay off the caption so the trigger carries identity; tag clothing, pose, shot, setting, and `1boy, penis` only when a partner is actually in frame; about 25–40 face-clear images; WD14 is a first-pass tagger, not the caption. No opened primary source shows those rules are wrong. One community article disagrees on hair/eyes; that is reported below and is not Kohya.

## Verdict

A first-pass tag for this LoRA is one short comma-separated Danbooru line, then a human edit. Kohya’s WD14 script writes general tags that clear a confidence threshold into a sidecar file. It does not write face geometry, ethnicity, acts, fluids, or a scene JSON. Civitai’s trainer manual (changelog through 2026-04-01) says that tag style is the preferred label for SD1.5 and SDXL, and lists Pony Diffusion V6 XL as an SDXL base. The same page prefers long JoyCaption sentences for Flux, and warns when an SDXL set is labeled in natural language.

Tags that change from photo to photo (shot, angle, pose, clothing, setting) are what the human keeps, so they stay promptable. Tags that are the character on every keeper (face, hair color, eyes) are what the human deletes, so they bake into the trigger. Kohya’s own undesired-tag example is `black eyes, black hair`. A June 2026 Civitai article puts hair and eye tokens in every caption on purpose; that is a different school, not a correction of Kohya.

Pony V6’s own card says the **checkpoint** was trained on both detailed captions and tags, so natural language is valid at inference. That is not a reason to train this LoRA on Flux-length paragraphs. Qwen, Z-Image, and Flux Klein caption advice is a different model family.

## 1. What the first pass records, and what the human keeps or cuts

Kohya’s tagger ([`docs/wd14_tagger_README-en.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/wd14_tagger_README-en.md)) runs `finetune/tag_images_by_wd14_tagger.py` and writes a `.txt` next to each image. Default model if `--repo_id` is omitted: `SmilingWolf/wd-v1-4-convnext-tagger-v2`. Default `--thresh` is **0.35** (lower = more tags, less accurate). The script splits labels into rating, general, and character ([`tag_images_by_wd14_tagger.py`](https://github.com/kohya-ss/sd-scripts/blob/main/finetune/tag_images_by_wd14_tagger.py): category ids `"9"`, `"0"`, `"4"`; the first four scores are ratings). General and character tags are kept only when they clear the threshold. A rating tag is written only if `--use_rating_tags` or `--use_rating_tags_as_last_tag` is set. `--frequency_tags` prints how often each tag fired, which is the practical way to see what is constant across the set. `--undesired_tags` drops named tags; the documented example is `black eyes,black hair`. `--always_first_tags` forces listed tags to the front when they appear; the documented example is `1girl,1boy`. `--remove_underscore` turns Danbooru `black_hair` into `black hair`.

That file is the first pass. It is not the training caption. Civitai’s trainer ([education page](https://education.civitai.com/using-civitai-the-on-site-lora-trainer/), last listed update **2026-04-01**) says the same job in product language: WD Tagger 1.4 writes “short comma separated descriptions.” Controls on that page that match a human pass: Max Tags, Min. Threshold (default **0.4**), Blacklist, Prepend Tags (trigger), Append Tags, and per-tag replace/remove after the run. The [glossary](https://education.civitai.com/lora-training-glossary/) calls WD14 “an excellent image-to-text tagger” trained on Danbooru, and lists BLIP and GIT as separate sentence captioners.

**Vary (keep in the caption)** means: the thing is not the identity, and you want to change it at prompt time. [Pro Tips, 2025-03-06](https://civitai.com/articles/12229/pro-tips-cheatsheet-lora-training) (Civitai community article, not the education site): “Tag what you want your model to learn. Don’t tag what you want to be baked into your LoRA.” The character example there is outfit parts: tag them and they can be prompted away; leave them untagged and they stick to the character. Tip 8: once the character is represented, “everything except the thing you’re training for” should differ across images — poses, angles, styles. Tip 4 of the same article: fewer tokens; auto-caption output should be hand-edited (the sword/boots examples collapse duplicate tags).

**Omit (so it bakes into the trigger)** means: the trait is the character and is present on the keepers. Kohya does not write that policy in prose. It does ship `--undesired_tags` with `black eyes, black hair` as the example of tags not to emit. Pro Tips rule 2 is the policy sentence. A community comment on [r/StableDiffusion `1o2212u`](https://www.reddit.com/r/StableDiffusion/comments/1o2212u/pony_lora_training_giving_messed_up_results/) says to start `ohwx, 1girl` and remove `brown eyes, brown hair, medium hair, wavy hair`, because the caption should not include traits unique to the character. This session could not reload that thread (Reddit returned a login redirect), so the commenter name and post date were not re-checked here. The search excerpt matches the quote already used in [`2026-10-12-pony-char-lora-settings-review.md`](2026-10-12-pony-char-lora-settings-review.md). Treat it as community, not official.

**Dissent, not a correction:** [article 31467, 2026-06-15](https://civitai.com/articles/31467/dataset-prep-for-character-loras-how-the-033-identity-ratio-actually-works) puts `white_hair` and `ice_blue_eyes` in both close-up and in-context captions so the trigger is always paired with those tokens. That article is one author’s dataset spec. It does not match Kohya’s undesired-tag example or Pro Tips rule 2. Local policy stays with “omit identity.”

Nothing opened says a partner must be captioned as a structured field. Kohya will emit `1boy` (and anatomy tags) only when those general tags clear the threshold. `--always_first_tags "1girl,1boy"` puts them first **when they appear**. That is compatible with tagging `1boy, penis` only on frames that actually contain a partner. No opened source requires those tags on solo frames.

## 2. VLM taxonomy vs a short WD14 line

The right **training caption** first pass for this LoRA is the short tag line. A VLM may still review an image against the broad taxonomy, but that review is a separate observation record; it is not the Kohya caption and must not be copied wholesale into the `.txt` sidecar.

Kohya’s fine-tune overview still separates the two tools ([`docs/fine_tune_README_ja.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/fine_tune_README_ja.md)): BLIP makes a caption (a sentence); DeepDanbooru or WD14 makes tags. The LoRA dataset path used here is the tag file, not a BLIP paragraph and not a JSON document. The tagger’s output categories are rating, general, and character. There is no face-geometry, ethnicity, act, fluid, or scene object in that script.

Civitai education draws the same line for **which base** gets which label. Tag / WD14 for SD1.5 and SDXL. JoyCaption natural-language sentences for Flux. Choosing Flux with tag captions, or SDXL with natural-language captions, raises an informational warning. The warning can be ignored; the stated preference is still tags for SDXL.

A multi-wave VLM taxonomy (face geometry, ethnicity, acts, fluids, full scene JSON) is a review or fitness record. It is the wrong object to drop into Kohya’s `.txt`. Kohya splits captions on a separator (default comma) and shuffles or drops those pieces. A JSON blob is one unusable string, or a pile of keys the Pony CLIP was not trained to treat as Danbooru tags.

### Recommended VLM review → caption boundary

For the current CRP v18 / Pony character-identity lane, keep two products per image:

1. **Review record:** the VLM may consider the full 62-key inventory in [`char_lora/LORA_CAPTION_KEYS.json`](../../char_lora/LORA_CAPTION_KEYS.json). Store only image-grounded observations, with an explicit `unknown` / `not_visible` / `not_applicable` outcome where needed. Include the source image hash, model/prompt version, confidence as a review-priority hint, and a short visual evidence note. Confidence is not proof; a human accepts, edits, or rejects each proposed observation. The `career_act` crosswalk is Atlas metadata, not an image-visible field. Keep these review records and any media local; do not put media in Atlas_DB or a GitHub commit.
2. **Training sidecar:** after human review, a deterministic allowlist emits the existing one-line contract: `{trigger}, 1girl, {shot}, {view}, {pose or visible act}, {clothing}, {setting}`; add `1boy, penis` only on an actual partner frame. Use the established canonical tag vocabulary. Do not serialize review JSON, confidence, provenance, or every taxonomy result into `.txt`.

| VLM review role | Taxonomy examples | Caption decision for this identity LoRA |
|---|---|---|
| **Variable, directly visible** | composition / shot, camera angle / view, pose, position, clothing, nudity, setting; a clearly depicted act | Candidate for the short caption, only if it changes across keepers and a human confirms it. Collapse overlapping keys to one canonical tag per concept. |
| **Conditional partner / group** | actor count, group elements, visible partner anatomy | Use the current partner rule only when the partner is actually in frame; do not infer an off-frame partner from context. |
| **Identity/profile observation** | ethnicity, skin tone, hair, eyes, body type, breast/cup attributes, body modifications | Keep in the review/profile layer, not the caption by default. Do not let a VLM rewrite Atlas identity metadata from one image. |
| **Quality gate** | image quality, artifact flags | Use to flag/reject or route an image for human inspection; do not train the quality label as character identity. |
| **Interpretive or non-visual** | female arousal, emotional tone, intensity, extreme degradation, career act | Leave unknown or route to explicit human review unless a value is defined by direct visible evidence; never infer career metadata from the pixels. |

This is a **two-layer pipeline**, not a switch to broad captions:

```text
keeper → VLM taxonomy observations → human accept/edit/reject
       → caption allowlist + canonicalization → one-line .txt → Kohya
```

This preserves the taxonomy's value for cataloging and later analyses while keeping training labels aligned with the target concept and the base model. The separation is a design recommendation inferred from the local caption contract, Kohya's tag-sidecar mechanics, and the community discussion; Reddit posts are anecdotal and explicitly disagree on how much identity detail to caption. The recent r/StableDiffusion primer's useful middle ground is automated first-pass plus a deliberate human edit, while a separate thread recommends describing nuisance context so it remains controllable. Neither should be treated as a universal training law. ([primer, part 2](https://www.reddit.com/r/StableDiffusion/comments/1svsea1/a_primer_on_the_most_important_concepts_to_train/); [older tagging discussion](https://www.reddit.com/r/StableDiffusion/comments/15sijq3/how_to_actually_tag_my_picture_when_training_lora/)).

Pony V6’s card ([model 257749](https://civitai.com/models/257749/pony-diffusion-v6-xl), page updated 2026-09-29; the about-text is the model author) is about the **checkpoint**, not about LoRA sidecars. It says the model was trained on about 2.6M images, “about 50%” with “high quality detailed captions,” and that “all images [were] trained with both captions (when available) and tags.” The published inference template is `score_9, score_8_up, score_7_up, score_6_up, score_5_up, score_4_up, just describe what you want, tag1, tag2`, plus optional `source_*` and `rating_*`. So Pony can be prompted in natural language. Training a character LoRA is a smaller problem: bind one identity to a trigger and keep clothing, pose, and place changeable. Civitai’s SDXL label preference, and Kohya’s tag file, still point at the short line. Putting `score_*` / `source_*` on every training caption is a separate policy choice the V6 card does not require for LoRA datasets. This note does not add them.

## 3. Kohya: captions, keep_tokens, shuffle, dropout, WD14

Sources: [`docs/config_README-en.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md), [`library/args.py`](https://github.com/kohya-ss/sd-scripts/blob/main/library/args.py) help strings, [`library/dataset.py`](https://github.com/kohya-ss/sd-scripts/blob/main/library/dataset.py) `process_caption`, [`docs/train_network.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_network.md) §5, [`docs/train_network_advanced.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_network_advanced.md), installed tree `D:\.000_AI\tools\kohya_ss\sd-scripts` (same behavior).

| Knob | What Kohya actually does | Default |
|---|---|---|
| Caption file | DreamBooth-style: same stem as the image. Help text: extension of caption files. | `.caption` |
| `--shuffle_caption` | “shuffle separated caption.” Comma-separated pieces are shuffled. [`train_README-ja.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_README-ja.md) says the same in Japanese. | off |
| `--keep_tokens N` | “token means comma separated strings.” The first N pieces stay in place during shuffle. `kira queen, 1girl` is **two** pieces, not two CLIP tokens. | `0` |
| `--keep_tokens_separator` | A marker (docs use `\|\|\|`) that splits a fixed head, a flexible middle, and a fixed tail. The middle is what gets shuffled and tag-dropped. | empty |
| `--caption_dropout_rate` | “Rate out dropout caption (0.0~1.0).” In `process_caption`, a hit replaces the **whole** caption with `""`. | `0` |
| `--caption_dropout_every_n_epochs` | “Dropout all captions every N epochs.” | `0` |
| `--caption_tag_dropout_rate` | “Rate out dropout comma separated tokens.” Each flexible piece is kept or removed on its own draw. Pieces held by `keep_tokens` or by the `\|\|\|` fixed regions are not in that draw (`dataset.py`: dropout runs on `flex_tokens` only). | `0` |
| `--caption_separator` | Split/join string. Default comma. | `,` |

`shuffle_caption` and both dropout rates are optional. The config README’s character-style example turns shuffle on and sets `keep_tokens = 1` at `[general]`, with a note that a prefix is included in the shuffle, so `keep_tokens` must be counted with the prefix in mind. The GUI glossary repeats the same two ideas: shuffle comma-separated captions; “Keep n tokens” holds that many leading pieces out of the shuffle ([education glossary](https://education.civitai.com/lora-training-glossary/)).

SDXL LoRA training refuses text-encoder output caching when shuffle, whole-caption dropout, tag dropout, or token warmup is on ([`sdxl_train_network.py`](https://github.com/kohya-ss/sd-scripts/blob/main/sdxl_train_network.py) assert; also [`docs/train_SDXL-en.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_SDXL-en.md) and the advanced doc). Anima can store `caption_dropout_rate` inside a text-encoder cache ([`docs/anima_train_network.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/anima_train_network.md)). That Anima exception is not the Pony SDXL path.

WD14’s job, in Kohya’s words, is image tagging: produce the tag file the trainer will read. It is not a caption writer and it is not a dataset curator. The human still deletes identity tags, collapses duplicates (Pro Tips), and checks that a partner tag is only on partner frames.

Article 31467’s `caption_dropout: 0.3` (“randomly drop 30% of caption tokens”) does not match `--caption_dropout_rate`. That flag drops the entire caption with probability 0.3. Per-tag removal is `--caption_tag_dropout_rate`, and even then each tag is an independent draw, not “drop 30% of the line.” Kohya’s config example uses `caption_tag_dropout_rate = 0.1` next to `shuffle_caption = true`. Neither the config README nor Pro Tips requires 0.3.

## 4. Community, 2025–2026 (not official)

**Pro Tips, 2025-03-06** ([article 12229](https://civitai.com/articles/12229/pro-tips-cheatsheet-lora-training)). Civitai community post. Dataset and captions dominate hyperparameters (Tip 1: if Prodigy has not learned the character in about 3000–5000 steps, the images or captions are wrong). Character captions should be short. Tag controllable details; do not tag what should bake. Tip 8 does not give an image count. It says be picky, and vary everything except the concept, including pose and angle. Resolution matters; upscaling the set can invent detail (Tip 10).

**Article 31467, 2026-06-15** ([link](https://civitai.com/articles/31467/dataset-prep-for-character-loras-how-the-033-identity-ratio-actually-works)). Civitai community post. About **30–60** images. About a third close-ups / head-and-shoulders, about two thirds full-body in varied places, poses, and outfits. The author says **0.25–0.4** is a usable band around that third, and that the exact fraction is not magic. Failure modes named there: almost-all close-ups lose the body; almost-all context shots lose the face on close-ups. Caption examples in that post **include** hair and eye tokens. That part disagrees with local policy and with Pro Tips rule 2. The 30–60 count overlaps the local 25–40 band; it does not show 25–40 is wrong. Image mix (some face-clear, some in-context) is the part that matches Tip 8 and the local “face-clear” rule.

**r/StableDiffusion primer, part 1, 2026-04-26**, u/AwakenedEyes ([`1svsa4g`](https://www.reddit.com/r/StableDiffusion/comments/1svsa4g/a_primer_on_the_most_important_concepts_to_train/)). Community. The post says the worked examples are models “like Chroma, Qwen, Flux Klein or Z-Image,” so its **caption style** is not a Pony prescription. The dataset-variety list is still the clearest 2026 naming of angle and shot, and it matches Pro Tips Tip 8: the identity repeats; everything else should not. Named there: front, profile, three-quarter, rear; from above and from below; extreme close-up, close-up, portrait, medium, cowboy, middle-full, full body, wide; varied background, action, light, clothes. Hair color and hair style are varied only if they are **not** part of the character; if the character is always blue-haired, every image should show that. Beginner mix in that post: at least half headshots, about a quarter full-body. Also “about 15 portraits and about 10 full body” as an easy set. Those counts are from a newer-model guide. They sit next to local 25–40; they do not replace it.

**Part 2 of that primer** ([`1svsea1`](https://www.reddit.com/r/StableDiffusion/comments/1svsea1/a_primer_on_the_most_important_concepts_to_train/)) did not load in this session (fetch timeout). A search excerpt says captions should be natural language “except for older models like SD1.5 and SDXL which prefer short tags,” and that the caption should name camera angle, height, and zoom. Until the page is opened, that sentence stays an unverified excerpt. It points the same way as Civitai education if it is accurate: SDXL gets short tags.

**Pony LoRA thread** [`1o2212u`](https://www.reddit.com/r/StableDiffusion/comments/1o2212u/pony_lora_training_giving_messed_up_results/): page did not load this session. Search excerpt only, community. The advice in the excerpt is the identity-omit rule above, plus a caption that already contained framing, clothing, expression, and place (`upper body`, `black jacket`, `outdoors`, `brick wall`). OP described about 20 images, faces clear, mostly portraits plus some full body and cowboy shots.

NSFW-specific caption rules for a **Pony** character LoRA were not found on a page that loaded. The Z-Image body-part thread [`1q1r5ru`](https://www.reddit.com/r/StableDiffusion/comments/1q1r5ru/lora_training_with_different_body_parts/) is Z-Image, not Pony. Do not import it.

The Pony fast-training guide ([model 351583](https://civitai.com/models/351583/sdxl-pony-fast-training-guide)) did not load this session, so this note does not repeat an image-count claim from it.

## Not applicable to Pony SDXL

These want long natural-language captions, or they were not given a tag preference on a page this session opened. Do not use them as the caption format for CyberRealistic Pony.

| Model | What was actually opened | Caption implication |
|---|---|---|
| **Flux** | [Civitai Flux quickstart](https://education.civitai.com/quickstart-guide-to-flux-1/), changelog through **2025-07-31**. “Danbooru comma separated captioning does not seem to be effective.” Natural-language narrative captions are “a lot more effective.” The trainer page says JoyCaption is the preferred Flux label and warns on tag-style Flux sets. | Not the Pony LoRA caption. |
| **Flux.2 / Flux2 Klein, Qwen-Image, Z-Image** | Trainer page (2026-04-01) lists Flux2 Klein 4B/9B, Qwen-Image, ZImageTurbo, ZImageBase as bases that use the **AI-Toolkit** engine. It does **not** say those four want long captions. | No first-party sentence in the opened trainer page. Still not a reason to change the Pony tag line. |
| **Qwen / Klein / Z-Image community** | Primer part 1 (2026-04-26) is written for those models. Z-Image dataset threads [`1pjyzs4`](https://www.reddit.com/r/StableDiffusion/comments/1pjyzs4/what_are_the_zimage_character_lora_dataset/) and [`1ue89ha`](https://www.reddit.com/r/StableDiffusion/comments/1ue89ha/lora_character_training_captioning_questions/) did not fully load; search excerpts say natural language or no captions, and Qwen3-VL as a captioner. | Not applicable to Pony SDXL. |

## What a first-pass tag row should contain

One line per image. Not JSON. WD14 may write the line; the human edits it before training. Fields below are only ones a loaded source names. Kohya itself has no shot/pose schema; it has a flat general-tag list.

**Head, every line (human, not the tagger):**

- Trigger word. Civitai education: Prepend Tags. Local: Atlas trigger.
- Class / count token `1girl`. Kohya’s `--always_first_tags` example includes `1girl`. With `--keep_tokens 2` and shuffle **on**, `trigger, 1girl` is the two pieces that stay put. Shuffle off means order is already fixed and `keep_tokens` does not reorder anything.

**Keep when the photo shows it and it is not identical on every keeper** (Pro Tips rule 1–2; primer 2026-04-26 names the angle and shot words; article 31467 names pose, outfit, and environment):

- **Shot / framing** — close-up, portrait, upper body, cowboy, full body (primer’s zoom list). WD14 will often emit the Danbooru crop tag; the human checks it.
- **Angle** — front, profile, three-quarter, rear, from above, from below (primer). Same rule: if one angle dominates and is never tagged, it bakes (primer’s front-facing example; Pro Tips Tip 8).
- **Pose / action** — what the body is doing (primer “varied actions”; article 31467 “pose”).
- **Clothing** — garments actually worn, including nude when that is the outfit (Pro Tips outfit-part example).
- **Setting** — place and background (primer “varied backgrounds”; article 31467 “library” / environment).

**Person count, only when true of that frame:**

- `1boy` when a second person is in frame. Kohya’s example is `--always_first_tags "1girl,1boy"`, which fires when the tag is present. No opened source defines a separate partner column or an act/fluid taxonomy.

**Strip before train** (do not leave these in the `.txt`):

- Hair color, eye color, and other traits that are the character on every keeper. Mechanism: `--undesired_tags` (Kohya example `black eyes,black hair`). Policy: Pro Tips rule 2. Use `--frequency_tags` to see which tags are on almost every file; those are the bake candidates.
- Quality and source boilerplate (`score_*`, `source_*`, `rating_*`) unless a later policy chooses them. WD14 does not emit `score_*`. Rating tags are off unless the flag is set. The V6 card uses them as **inference** tags for the checkpoint.
- Face geometry, ethnicity prose, act names, fluids, and any VLM JSON. Not a WD14 category and not a Kohya caption field.

## What did not load

- Reddit JSON for `1o2212u`, `1jyxaxr`, `1hbezb9`, `1svsea1`, `1pjyzs4`, `1ue89ha` (login redirect or timeout). Excerpts above are search snippets, not re-read pages.
- [Pony fast guide, model 351583](https://civitai.com/models/351583/sdxl-pony-fast-training-guide) (timeout). No image-count claim taken from it in this note.
- Hugging Face `LyliaEngine/Pony_Diffusion_V6_XL` README raw URL returned 404. The V6 wording is from the Civitai model page that did load.

## Sources

- Kohya [`docs/wd14_tagger_README-en.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/wd14_tagger_README-en.md)
- Kohya [`finetune/tag_images_by_wd14_tagger.py`](https://github.com/kohya-ss/sd-scripts/blob/main/finetune/tag_images_by_wd14_tagger.py)
- Kohya [`docs/config_README-en.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/config_README-en.md)
- Kohya [`library/args.py`](https://github.com/kohya-ss/sd-scripts/blob/main/library/args.py), [`library/dataset.py`](https://github.com/kohya-ss/sd-scripts/blob/main/library/dataset.py) `process_caption`
- Kohya [`docs/train_network.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_network.md), [`docs/train_network_advanced.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_network_advanced.md), [`docs/train_SDXL-en.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/train_SDXL-en.md), [`docs/fine_tune_README_ja.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/fine_tune_README_ja.md), [`docs/anima_train_network.md`](https://github.com/kohya-ss/sd-scripts/blob/main/docs/anima_train_network.md)
- [Civitai education — on-site LoRA trainer](https://education.civitai.com/using-civitai-the-on-site-lora-trainer/) (changelog through 2026-04-01)
- [Civitai education — LoRA training glossary](https://education.civitai.com/lora-training-glossary/)
- [Civitai education — Flux.1 quickstart](https://education.civitai.com/quickstart-guide-to-flux-1/) (changelog through 2025-07-31)
- [Pony Diffusion V6 XL](https://civitai.com/models/257749/pony-diffusion-v6-xl) (author card; page updated 2026-09-29)
- [Pro Tips Cheatsheet](https://civitai.com/articles/12229/pro-tips-cheatsheet-lora-training) (2025-03-06, community)
- [Article 31467](https://civitai.com/articles/31467/dataset-prep-for-character-loras-how-the-033-identity-ratio-actually-works) (2026-06-15, community)
- [Reddit primer part 1](https://www.reddit.com/r/StableDiffusion/comments/1svsa4g/a_primer_on_the_most_important_concepts_to_train/) (2026-04-26, u/AwakenedEyes, community; newer-model framing)
