# atlas_gallery_organize CLI reference

Entry: `D:\.000_AI\.70_NSFW_Pipeline\scripts\atlas_gallery_organize.py`  
Module: `comfyui_harness/gallery_organize.py`  
Default Atlas root: `D:\.101_Persona_Metadata_Atlas`

## Subcommands

| Command | Default | `--apply` |
|---|---|---|
| `scan` | Write `SCAN_*.json` under `metadata/archive/gallery_duplicates/` | n/a |
| `delete-dupes` | Dry-run plan | Unlink exact SHA extras; retain one deterministic keeper |
| `ensure-stages` | Create `stages/10_dup_clean` only | n/a |
| `migrate-stages` | Dry-run | Move legacy root + `imported/**` → `10_dup_clean` |
| `queue-solo` | Retired. Exits without moving files | n/a |
| `classify-solo` | Retired. Exits without moving files | n/a |
| `promote-lane` | Retired. Exits without moving files | n/a |
| `promote-ready` | Retired. Exits without moving files | n/a |
| `migrate-ready-lanes` | Retired. Exits without moving files | n/a |
| `export-tags` | Rebuild `{slug}/metadata/observations/gallery-tags/tags.db` from hub | n/a |
| `route-flags` | Retired. Exits without moving files | n/a |
| `tag-accepted` | Retired. Exits without moving files | n/a |
| `readiness` | Read-only profile, intake, reference, and hub check | n/a |
| `status` | Print counts | n/a |

Common flags: `--slug`, `--atlas-root`, `--json`, `-v`.

Character LoRA path: `.70_NSFW_Pipeline/char_lora/README.md`.

W1–W6 extract is archived. The commands below rerun that fitness scan only:

```text
python scripts/atlas_gallery_extract.py extract --slug {slug} --lane solo_char --limit 8
python scripts/atlas_gallery_extract.py extract --slug {slug} --lane multi_act --limit 8

# Lane fitness sandbox (never export-tags from this DB):
python scripts/atlas_gallery_extract.py --db D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations_lane_eval.db ^
  extract --slug {slug} --lane multi_act --limit 16

# Quality quarantine (sandbox first):
python scripts/atlas_gallery_organize.py route-flags --slug {slug} --lane solo_char ^
  --db D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations_lane_eval.db
python scripts/atlas_gallery_organize.py route-flags --slug {slug} --lane solo_char ^
  --db D:\.101_Persona_Metadata_Atlas\.80_DBs\persona_gallery_observations_lane_eval.db --apply

# Promote HITL shortlist sandbox → hub (no VLM), tag stages, then export-tags from hub:
python scripts/atlas_gallery_extract.py promote-from --slug {slug} --obs-ids ID,ID --accept
python scripts/atlas_gallery_organize.py tag-accepted --slug {slug}
python scripts/atlas_gallery_organize.py tag-accepted --slug {slug} --apply
python scripts/atlas_gallery_organize.py export-tags --slug {slug}

# Before a full gallery pass. confidence=high is preferred-file, not field review.
python scripts/atlas_gallery_organize.py readiness --slug {slug}
```

`tag-accepted` refuses `persona_gallery_observations_lane_eval.db`. `media/images/sources/user_uploads/` outranks gallery stills only when ``metadata/observations/user_uploads/_reference_manifest.json`` marks the file `reviewed: true`.

Keeper policy (exact SHA): prefer non-`g_*` basename, then shallow path, then lex smallest relative path.

## Stage name constants

Live stage: `10_dup_clean`. The names below remain so status can count folders that already exist. Do not create them for new work.

`00_inbox` `10_dup_clean` `20_solo_queue` `21_solo_pass` `22_multi_hold` `23_reject`  
`30_wave_solo_char` `31_wave_multi_act` `32_second_pass`  
`40_VLM tagged` `50_LLM Focused Review` `51_Second Pass` `52_Third Pass` `55_User_Reviewed`  
`90_ready_waves` (legacy)

## Shelves (wave extract archived)

| Shelf | Folder |
|---|---|
| Solo | `30_wave_solo_char` |
| Multi | `31_wave_multi_act` |
