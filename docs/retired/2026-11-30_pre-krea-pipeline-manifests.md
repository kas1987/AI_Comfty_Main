# Pre-Krea pipeline script manifests (Wave A)

**Date:** 2026-11-30  
**Retired from:** `.70_NSFW_Pipeline/scripts/`  
**Archive home:** `archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/` (git-ignored; this file is the tracked index)

## What moved

- All `scripts/nsfw_*` files (manifests, tier scores, PeriodFocus, Pony/SDXL/IL LoRA catalogs, `nsfw_wan_batch.py`, `nsfw_source_gen.py`, …) — **97 files** (+ `vlm_score_nsfw.py` = 98 total)
- Pony / SDXL / Illustrious queue runners: `queue_pony_*.py`, `queue_sdxl_lora_catalog.py`, `queue_illustrious_lora_catalog.py`
- `vlm_score_nsfw.py` (depends on archived `nsfw_batch_manifest.json`)

## Still live in `scripts/` (Krea / Atlas spine)

`run_focus_matrix.py`, `exercise_board.py`, `reconcile_miga_runs.py`, `act_sweep.py`, `atlas_*`, `profile_image_intake.py`, `gallery_*`, `matrix_out_cleanup.py`, and other non-`nsfw_*` CLIs. Legacy `queue_*` — Wave B: [`2026-11-30_pipeline-legacy-queues.md`](2026-11-30_pipeline-legacy-queues.md).

## Historical evidence copies

- Rolled-up human scores may still be cited in [`library/checkpoints.json`](../../.70_NSFW_Pipeline/library/checkpoints.json) and [`library/checkpoint_tier_fit.json`](../../.70_NSFW_Pipeline/library/checkpoint_tier_fit.json) — **legacy only**, not runnable checkpoint routes (see [`MODEL_HOSTS.md`](../../MODEL_HOSTS.md)).
- [`library/nsfw_vlm_scores.json`](../../.70_NSFW_Pipeline/library/nsfw_vlm_scores.json) retained as a snapshot; do not treat VLM scores as SoT.

## Do not resurrect

Do not copy manifests back into `scripts/` or reference Pony/SDXL queue CLIs in launchers or agent docs as live paths.