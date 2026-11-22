# Pipeline migration recovery and retirement record — 2026-10-13

## Current state

The active code is under `D:\.000_AI\.70_NSFW_Pipeline`. Do not use `D:\.000_AI\NSFW_Pipeline`; that junction was removed on 2026-10-24. `D:\.000_AI\.90_Pipeline` was a compatibility junction straight to `.70_NSFW_Pipeline`; it was **retired 2026-11-22**, so the pipeline is reachable only as `.70_NSFW_Pipeline`. Micro taxonomy is at `D:\.000_AI\.01_Taxonomy`; operational database home is `D:\.000_AI\.80_DBs\pipeline`; research notes are in the Studio Library; performer indexes are intended at `D:\.000_AI\.80_DBs\pipeline\indexes`.

## Data discrepancy

During the rehome, the original 27-file pipeline database directory (about 220 MB) and 57-file `agents/results` index directory (about 25 MB) were observed at their new targets, then later read-only checks found those target directories empty. A drive-wide filename search, Recycle Bin search, and Volume Shadow Copy query did not locate the missing Miga database, performer indexes, or the other former pipeline stores. This incident was resolved by retiring the unrecoverable historical files and creating a fresh operational baseline, as recorded below.

The recoverable `fluid_acts.db` (28,672 bytes) and `scene_taxonomy.db` (8,077,312 bytes) were restored by copy from `D:\.000_AI_LoRA_Lab\data\training\migration_backups\`; both report `PRAGMA quick_check = ok`. Their original backups remain intact. The other stores and index files have not been recovered.

## Resolution — fresh baseline authorized

The user chose to retire the unrecoverable historical state and build fresh. No further historical recovery is pending. The two verified restored stores were retained unchanged. New empty schemas were initialized for `miga.db`, `mastery.db`, `gen_intelligence.db`, `exercises.db`, `hub_notes.db`, and `video_extract.db`; the missing historical run and review rows were not recreated. The performer index folder remains empty by design.

Integrity checks (`PRAGMA quick_check`) returned `ok` for all eight current Pipeline DBs: the six initialized schemas plus the retained `fluid_acts.db` and `scene_taxonomy.db`. `seed_library.db`, `run_index.db`, Atlas-owned DBs, and other shared `.80_DBs` stores were left untouched.

## Historical incident and retired state

- The old stores and indexes remain retired; treat the rebuilt databases as a new operational baseline.
- If old external backups later surface, preserve them separately and compare before any import.
- Rebuild derived indexes only from current verified source data. Do not recreate missing human curation or run evidence from assumptions.

## Cleanup state

The pipeline code move, taxonomy move, research move, Matrix Reviewer move, and 125 scratch-script archive remain in place. At the time of this record, `.90_Pipeline` and the child compatibility junctions remained. Active references were subsequently migrated. The physical code home is `.70_NSFW_Pipeline`. The unnumbered `NSFW_Pipeline` junction was removed on 2026-10-24 and the `.90_Pipeline` alias junction on 2026-11-22, leaving `.70_NSFW_Pipeline` as the only name.

Completed 2026-10-13 (fresh-start cleanup): generated dependency/cache directories purged (`.pytest_cache`, `comfyui_harness/__pycache__`, `comfyui_harness/.pytest_cache`, `scripts/__pycache__`, Matrix Reviewer `node_modules` — reinstall with `npm install` only if the Vite dev server is needed again; the built `dist` is untouched). Legacy empty `models/` and `output/` slots removed (junction targets in `Models/` verified intact; fallback image roots in `serve_nsfw_scoreboard.py` / `vlm_score_nsfw.py` repointed to the Studio migration archive). `logs/` retired to `archive/runlogs_retired_2026-10-03/` (13 files, all 2026-10-03).
