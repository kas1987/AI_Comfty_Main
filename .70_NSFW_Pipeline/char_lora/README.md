# Character LoRA — Kohya ops

W1–W6 gallery waves are **archived**. A character LoRA is a small keeper set and one caption line per image.

> **Host note, 2026-11-22 — this page was written for CRP v18 / Pony.** That family was purged on
> 2026-11-22 (244 files, 39.03 GB) and `Models\loras\Pony\` no longer exists, so every `Pony\...`
> checkpoint name and output path below is **historical**. The dataset half of this page — keeper
> set, caption line, export layout — is host-agnostic and still current. Krea-2 is the live host
> (`MODEL_HOSTS.md`), but **no character-LoRA training run has been validated on it yet**, so the
> CRP settings here are not a Krea-2 template.

## Path

1. Use the gallery shelves as they are. Face rejects stay in `23_reject`. Solos sit in `30_wave_solo_char`. Multis sit in `22_multi_hold`, `31_wave_multi_act`, `34_MFF`, `35_MFM`, and `36_Group`. Do not run a wave extract on them.
2. Copy about **25–40 face-clear keepers** into `{slug}/media/images/stages/55_User_Reviewed/`. Include front, side, rear, and looking-back frames, nude close and far, and any partner frame you intend to tag.
3. Write a `.txt` beside each keeper:

```text
{trigger}, 1girl, {shot}, {view}, {pose or act}, {clothing}, {setting}
```

Add `1boy, penis` only when a partner is in the frame. Leave face, hair color, eyes, cup, ethnicity, and aliases off the line.

The unrefined category list parsed from the taxonomies is [`LORA_CAPTION_KEYS.json`](LORA_CAPTION_KEYS.json). Every key is `refine` until it is kept or dropped. Tag values stay in `.01_Taxonomy`.

### VLM review is separate from the training caption

Use the 62-key inventory for a broad, image-grounded VLM review record. Keep unknown / not visible / not applicable distinct from a negative finding; attach confidence, evidence, source-image hash, and model/prompt version for human adjudication. Confidence routes review; it is not truth. Do not copy the review JSON into a Kohya `.txt` sidecar.

After human review, compile only the current allowlist into the one-line caption above: trigger, `1girl`, shot, view, pose or clearly visible act, clothing, setting, and partner tags only when the partner is in frame. Stable identity observations remain profile metadata; they do not rewrite Atlas profiles from one image. `career_act` is a Bridge/Atlas metadata value, not a visual tag. Taxonomy definitions and Bridge crosswalk files remain owned by `.01_Taxonomy`; keep review records and all media local, with no media committed to Atlas_DB.

Policy and rationale: [`../agents/research/2026-10-12-lora-caption-first-pass.md`](../agents/research/2026-10-12-lora-caption-first-pass.md) · taxonomy inventory: [`LORA_CAPTION_KEYS.json`](LORA_CAPTION_KEYS.json).

4. Export. An existing `.txt` is copied. A keeper with no sidecar gets `{trigger}, 1girl` only.

```text
cd D:\.000_AI\.70_NSFW_Pipeline
python scripts/export_char_lora_dataset.py --slug kira_queen
```

5. Train on CRP v18 when asked. Do not start Kohya from this file alone.

```text
D:\.000_AI\Start_Kohya.bat
```

After files move, refresh the current index:

```text
python scripts/gallery_current.py refresh --slug kira_queen
```

Locked Kira captions also live in that slug’s `char_lora/char_lora.db`. Re-export copies the sidecars. It does not rebuild them from waves.

## Start Kohya

Opens Gradio at http://127.0.0.1:7860 (`tools/kohya_ss` via `uv`).

## Export layout

```text
D:\.000_AI\.20_Matrix_Seeds\char_lora_datasets\{slug}\{run_id}\
  img\{repeats}_{trigger_safe} woman\   # images + .txt
  CAPTION_RULES.md
  DATASET_MANIFEST.json
  (optional) {slug}_char_lora.zip
```

Default source: Atlas `media/images/stages/55_User_Reviewed/`. Also merges hub `accepted` paths when present. Packs under 20 images are path checks, not a production identity train.

## Pipeline hosts (Women / NSFW — Screening Triad)

Live SoT: [`.70_NSFW_Pipeline/CONTEXT.md`](../CONTEXT.md) § Screening Triad · [`FINDINGS_INDEX.md`](../FINDINGS_INDEX.md) · cookbooks [`checkpoints/INDEX.md`](../manual_analysis/cookbooks/checkpoints/INDEX.md).

> **Retired host table.** The rows below name the Pony hosts that the 2026-10 training passes used.
> They are kept as the record of those runs; the live host list is `MODEL_HOSTS.md`.

| Role (retired) | Checkpoint (historical) |
|---|---|
| **Default gen + train** | `Pony\cyberrealisticPony_v180Coreshift_pruned_fp16.safetensors` (CRP v18) |
| Loop workhorse / compare | `Pony\cyberrealisticPony_v170.safetensors` (CRP v17) |
| Soft-real Triad seat | `SDXL\perfectionRealisticILXL_60.safetensors` (Perfection ILXL) |
| **Out of Triad (hist)** | PR23 / ponyRealism ULTRA / Ultra BSY — older eth/PeriodFocus arms; **not** preferred for cast, detail, or char LoRA |

Train on the host you will load in Comfy for that persona. LoRAs do not travel cleanly across merges. Do not default char LoRA train to PR23/ULTRA.

## Train in Kohya GUI (character — retired host, see banner)

1. Open **LoRA** tab (not DreamBooth).
2. **Load** preset: the Pony-era `presets/pony_char_prodigy.json` went with the host — it never existed in git history, so there is nothing to retarget. Start from a fresh Kohya preset and record it beside the run.
3. Set:
   - **Pretrained model:** CRP v18 path above (or `--pretrained` override recorded in the manifest)
   - **Image folder:** `...\char_lora_datasets\{slug}\{run_id}\img` (parent of the repeats folder)
   - **Output dir:** `D:\.000_AI\Models\loras\Krea2\characters\{slug}` (was `Models\loras\Pony\...`, which is gone)
   - **Output name:** `{slug}_char_v1`
4. Start training only when asked. Save every epoch; pick by sample images.
5. Inference in ComfyUI-Art on the **same** host ckpt: `LoraLoader` — Character strength ~0.7–0.9.

## What “good” looks like on CRP

Train on **CRP v18** (same file you generate with). Char LoRA = identity. Tag a pose or act when it is in the frame so it stays changeable.

| Do | Don’t |
|---|---|
| ~25–40 face-clear keepers | Train the whole gallery |
| NSFW personas: nude close and far, plus the poses you want to call | An all-clothed set, or one pose only |
| Tag shot, view, pose or act, clothing, setting | Paste archived W1–W6 JSON into captions |
| Leave face, hair, eyes on the trigger | Bake one wardrobe or one bedroom |
| Inference strength ~0.7–0.9 on CRP | Expect a CRP LoRA to travel cleanly to PR23/ULTRA |

## Archived

W1–W6, `atlas_gallery_extract.py extract`, and `drain_solo_wave_extract.py` are fitness history. The contract remains at [`.01_Taxonomy/contracts/gallery_observation_waves.md`](../.01_Taxonomy/contracts/gallery_observation_waves.md) with `status: archived`. `--fitness` still reruns that scan. It is not a step on this path.
