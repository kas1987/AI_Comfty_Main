# NSFW Pipeline ownership and migration register

Updated: 2026-11-30. `.70_NSFW_Pipeline` is the physical and canonical Pipeline home. The unnumbered `NSFW_Pipeline` junction was removed 2026-10-24. The `.90_Pipeline` compatibility alias was **retired 2026-11-22**, so `.70_NSFW_Pipeline` is now the only name. New links use `.70_NSFW_Pipeline` only.

## Canonical homes

| Resource | Canonical home | Compatibility / status |
|---|---|---|
| NSFW generation, scoring, run tracking, Hub code | `D:\.000_AI\.70_NSFW_Pipeline\` | Active code home |
| Micro taxonomy + Bridge contracts | `D:\.000_AI\.01_Taxonomy\` | `.70_NSFW_Pipeline/.01_Taxonomy` junction |
| Pipeline SQLite stores | `D:\.000_AI\.80_DBs\pipeline\` | `.70_NSFW_Pipeline/db` junction; fresh schemas rebuilt |
| Performer indexes / manifests | `D:\.000_AI\.80_DBs\pipeline\indexes\` | `.70_NSFW_Pipeline/agents/results` junction; target intentionally empty; historical source files were retired |
| Mastery evidence, matrices, cookbooks, character cards | `D:\.000_AI\.75_Manual_Analysis\` | Junction `manual_analysis`; policy [`docs/MANUAL_ANALYSIS_RELIANCE.md`](../docs/MANUAL_ANALYSIS_RELIANCE.md) |
| General ComfyUI, prompting, checkpoint, and pipeline research | `D:\.000_AI_Studio_Lib\docs\comfyui\pipeline-research\` | `agents/research` junction; 18 notes moved |
| Generated still keepers | `D:\.000_AI_Studio_Lib\media\curated\pipeline\` | Wan video was retired 2026-10-28; see `Models/VIDEO.md` |
| Matrix Reviewer (retired 2026-11-28) | `D:\.000_AI\archive\retired_2026-11-28_matrix-reviewer\` | was `tools/matrix-reviewer` |
| LoRA training data / training process | `D:\.000_AI_LoRA_Lab\` | Previously moved; see Lab training migration notes |

## Current pipeline contents

- Keep active: `scripts/` (Krea/Atlas spine — no `nsfw_*`, no `queue_*`, no `_score_*` importers), `comfyui_harness/`, `tests/` (Challenges JSON = historical prompts only), `library/`, operating docs. Matrix queue: `run_focus_matrix.py`; scaffolds: [`docs/MATRIX_SCAFFOLD_AND_SCORE.md`](../docs/MATRIX_SCAFFOLD_AND_SCORE.md). Krea cookbook pilots: `manual_analysis/cookbooks/checkpoints/krea2_turbo/Director Notes/queue_*.py`. Archives: [`docs/retired/`](../docs/retired/) (incl. `matrix-score-imports`).
- **Active script spine:** `run_focus_matrix.py`, `exercise_board.py`, `act_sweep.py`, `atlas_gallery_organize.py`, `profile_image_intake.py`, `matrix_out_cleanup.py`. Miga optional (`--miga`); `reconcile_miga_runs.py` manual for legacy rows only — [`docs/retired/2026-11-30_miga-optional-audit.md`](../docs/retired/2026-11-30_miga-optional-audit.md).
- Reversible archive: 125 `_tmp*` scripts are in `archive/oneoff-scratch-scripts_2026-10-13/` with a restore list.
- Active scripts, launch settings, workspace files, and operational references were migrated to `.70_NSFW_Pipeline`. The unnumbered `NSFW_Pipeline` junction was removed on 2026-10-24. The `.90_Pipeline` alias junction was retired on 2026-11-22, leaving `.70_NSFW_Pipeline` as the single name.
- Current physical root has no `models/`, `output/`, or `logs/` directories. Earlier inventory notes about those folders were stale.
- No bulky duplicate Pipeline tree is present.
- Taxonomy, DB, and manual-analysis paths use compatibility junctions to their canonical homes. Matrix Reviewer junction removed 2026-11-28.

## Retired historical state and fresh baseline

The former DB and performer-index files were not recovered; the user authorized retiring that missing historical state and building fresh schemas. Active stores were initialized empty; verified Fluid Acts and Scene Taxonomy recovery copies were retained. The indexes folder remains intentionally empty. See [`MIGRATION_RECOVERY_REQUIRED_2026-10-13.md`](MIGRATION_RECOVERY_REQUIRED_2026-10-13.md) for the per-store status.

## Migration completed so far

- Moved the physical pipeline root from `.90_Pipeline/` to `.70_NSFW_Pipeline/`; `NSFW_Pipeline` was removed on 2026-10-24 and the `.90_Pipeline` alias junction on 2026-11-22.
- Moved Micro taxonomy to `.01_Taxonomy/` and created the compatibility junction.
- Moved general research to the Studio Library, performer-index folder to the `.80_DBs` destination, and Matrix Reviewer to root `tools/`; installed compatibility junctions.
- Updated the canonical DB helper to `.80_DBs/pipeline/` and adjusted selected owner docs and launch guidance.
- Moved scratch scripts to archive; no scripts or human evidence were deleted.

The fresh-schema decision is complete. Remaining cleanup is compatibility-reference migration, cache housekeeping, and review of archived scratch scripts; the former index history remains retired.
