---
name: atlas-gallery-organize
description: >-
  Atlas gallery organization: exact SHA dedupe, staged folders
  (10→20→21/22/23→30/31/32→40 VLM→50/51/52→55), VLM solo classify, and profile tags.db export.
  W1–W6 wave extract is archived. Character LoRA steps live in
  .70_NSFW_Pipeline/char_lora/README.md.
  Use when organizing Persona Metadata Atlas galleries or extending
  atlas_gallery_organize.py.
---

# Atlas Gallery Organize

Deterministic playbook for Cline, Cursor, and other agents. Do not invent a parallel gallery layout.

## Ownership

| Concern | Owner |
|---|---|
| Profile Meta | `D:\.101_Persona_Metadata_Atlas\.01_Active_Atlas_Profiles\{slug}\metadata\profile\CHARACTER_PROFILE.json` |
| Live stills | `{slug}/media/images/` recursively; processing stages live under `stages/` |
| Exact SHA extras | Deleted. `{slug}/metadata/archive/gallery_duplicates/MANIFEST.json` records the path. |
| Hub observations (write SoT) | `D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations.db` |
| Lane eval sandbox | `D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations_lane_eval.db` — archived W1–W6 fitness only; **never** `export-tags` |
| Profile tags projection | `{slug}/metadata/observations/gallery-tags/tags.db` (rebuild via `export-tags` from hub only) |
| Tooling | `D:\.000_AI\.70_NSFW_Pipeline\scripts\atlas_gallery_organize.py` |
| Extract | `scripts/atlas_gallery_extract.py` |
| Module | `.70_NSFW_Pipeline/comfyui_harness/gallery_organize.py` |
| Docs | `.70_NSFW_Pipeline/ATLAS.md` § Gallery organize |

Never write CHARACTER_PROFILE from gallery org. Not Score Evidence.

## Live layout

The numbered stage ladder is retired. `stages/10_dup_clean` is the only live stage: the parent set, one keeper each. Sorting happens in `lane_review`, beside `stages`, using the kayden_kross tree as the pattern. Playbook: `.70_NSFW_Pipeline/manual_analysis/cookbooks/lane_review/PLAYBOOK.md`.

```text
{slug}/
  media/
    images/
      stages/
        10_dup_clean/       # only live stage
      lane_review/
        Face/
        Ptosis/
        Act/                # Blowjob, Cumshot, Sex, Vaginal, Other
      sources/              # imported origin; user_uploads is below here
      collections/
      archive/
    videos/
    audio/
  metadata/
    profile/CHARACTER_PROFILE.json
    face/
    intake/legacy/
    observations/
      gallery-stages/STAGE_MANIFEST.json
      gallery-tags/tags.db
      gallery-tags/EXPORT_MANIFEST.json
      user_uploads/_reference_manifest.json
    archive/gallery_duplicates/MANIFEST.json
```

The roots `media/` and `metadata/` are stable. The Viewer and image inventory scan all supported images recursively below `media/images/`. Older numbered stage folders may still exist on a profile. Do not create them, and do not file new stills into them. Exact SHA extras are deleted; the keeper stays in `10_dup_clean`. A lane-review still is a second name for that same parent file.

## Quality warnings + isolation

Every wave normalize scores `mapped_json.quality` (codes, confidence, route). Always record/tag; move only isolate routes:

| Signal | Action |
|---|---|
| `multi_component` on `solo_char` | route → `31_wave_multi_act` |
| weak face / poison / fluid-without-primary | route → `32_second_pass` |
| `ethnicity_obs` / geometry / meta eye-body | warn + medium conf; **keep** (no auto-move) |

```text
python scripts/atlas_gallery_organize.py route-flags --slug {slug} --lane solo_char --db .../persona_gallery_observations_lane_eval.db
python scripts/atlas_gallery_organize.py route-flags --slug {slug} --lane solo_char --db .../persona_gallery_observations_lane_eval.db --apply
```

Do not `export-tags` from the eval DB. Hub accept still human-gated. `tag-accepted` moves accepted hub rows into `55_User_Reviewed` and updates `image_file.relative_path`. It refuses the lane-eval database and does not export tags.

## Tag and review ladder

`media/images/stages/40_VLM tagged/` is the shelf that shows an image has a VLM caption. NSFWVision, thesby V4.5, and Huihui 9B all use that one folder. The model id stays on the tag record, not in a new stage.

A reviewed caption moves forward. `32_second_pass` is still the weak-identity quarantine, not this ladder.

| Folder | Status |
|---|---|
| `40_VLM tagged` | A VLM wrote the current caption |
| `50_LLM Focused Review` | Focused LLM review of that caption |
| `51_Second Pass` | Second caption review |
| `52_Third Pass` | Third caption review |
| `55_User_Reviewed` | Human lock. Character LoRA exports from here |

## Profile readiness

`confidence: high` means the pipeline prefers `metadata/profile/CHARACTER_PROFILE.json`. It does not mean physical fields or aliases were reviewed. Run this before a full gallery pass:

```text
python scripts/atlas_gallery_organize.py readiness --slug {slug}
```

1. Disputed physical values stay in `metadata/intake/legacy/INTAKE.md` until a human merge. Use the profile numbers as current prompt defaults. Do not promote a scrape or VLM result into the profile.
2. Dedupe, then split solo, multi, hold, and reject. `media/images/sources/user_uploads/` is a separate gold-reference set. A file there outranks curated gallery stills only after the metadata manifest marks that file `reviewed: true`. Unreviewed uploads are not references. Gallery org never copies wave images into `media/images/sources/user_uploads/`.
3. For a character LoRA, stop here and follow `.70_NSFW_Pipeline/char_lora/README.md`. W1–W6 extract is archived.
4. `promote-from --accept`, then `tag-accepted --apply`, then `export-tags` from the hub only when a human has already accepted hub rows. Do not treat high confidence as that review.

The sample teaching-case table in older intake notes is not that slug's evidence. Alias names stay uncleared for record merge and training-image selection until `provenance.aliases_review` is `accepted`.

## Character LoRA

Ops: `.70_NSFW_Pipeline/char_lora/README.md`. That file is the path. This skill does not add steps.

`drain_solo_wave_extract.py` and `atlas_gallery_extract.py extract` are the archived wave scan. They require an explicit fitness rerun. They are not how a training set is built.

## CLI (cwd = `.70_NSFW_Pipeline`)

```text
python scripts/atlas_gallery_organize.py status --slug {slug}

# Phase 1 — exact SHA
python scripts/atlas_gallery_organize.py scan --slug {slug}
python scripts/atlas_gallery_organize.py delete-dupes --slug {slug}            # dry-run
python scripts/atlas_gallery_organize.py delete-dupes --slug {slug} --apply    # unlink exact SHA extras

# Phase 2 — dup clean, then lane review
python scripts/atlas_gallery_organize.py ensure-stages --slug {slug}
python scripts/atlas_gallery_organize.py migrate-stages --slug {slug} --apply
# Then intake and lane placement:
# python scripts/profile_image_intake.py --slug {slug}
# python -u scripts/profile_lane_parse.py --slug {slug} --tag-review --tag-dir .../lane_review/Multi

# Character LoRA — .70_NSFW_Pipeline/char_lora/README.md
# Archived wave extract (do not run for a training set):
# python scripts/atlas_gallery_extract.py extract --slug {slug} --lane solo_char --limit 8
# Human shortlist already accepted in the hub:
python scripts/atlas_gallery_extract.py promote-from --slug {slug} --obs-ids 14,2,5,7,3 --accept
python scripts/atlas_gallery_organize.py tag-accepted --slug {slug}
python scripts/atlas_gallery_organize.py tag-accepted --slug {slug} --apply
python scripts/atlas_gallery_organize.py export-tags --slug {slug}
```

Dry-run is default unless `--apply`. Load VLM first: `D:\.000_AI\Models\vision_language\Start_VLM.ps1 -Role nsfw`.

## Sort

`queue-solo`, `classify-solo`, `promote-lane`, `promote-ready`, `migrate-ready-lanes`, `route-flags`, and `tag-accepted` are retired. They exit without moving files. The VLM places each dup-clean still into `lane_review/Face`, `lane_review/Ptosis`, or `lane_review/Act` while it captions it. Recipe: `.70_NSFW_Pipeline/manual_analysis/cookbooks/lane_review/RECIPE.md`.

## Archived waves

W1–W6 is archived. Contract: `.70_NSFW_Pipeline/.01_Taxonomy/contracts/gallery_observation_waves.md`. Old `30` and `31` folders are historical shelves. `list_gallery_images` still reads them when they exist. Without `lane`: `30` → legacy `90` → `10_dup_clean` → root.

## GPU batches

- Lane-review caption batches follow the lane-review recipe. Do not queue the retired stage ladder.
- Between batches: rest until GPU ≤ ~62°C or min ~45s (4070 safe band ~65–78°C sustained; worry above ~85°C).
- Do not drain W1–W6. That scan is archived.

## Done checks

After any org change:

1. `status --slug {slug}` — counts match intent
2. Exact dedupe: `scan` shows `extra_copies=0` for live stages you care about
3. Tests: `python -m pytest comfyui_harness/tests/test_gallery_organize.py -q`
4. Do not reshape stages without updating this skill + `ATLAS.md` together

## More detail

- CLI flags and stage constants: [cli.md](cli.md)
- Hub map: `.70_NSFW_Pipeline/ATLAS.md`
