# Pipeline legacy queue CLIs (Wave B)

**Date:** 2026-11-30  
**Retired from:** `.70_NSFW_Pipeline/scripts/`  
**Archive home:** `archive/retired_2026-11-28_pre-krea2/pipeline-legacy-queues/` (git-ignored bytes; this file is the tracked index)

## What moved

Pony / SDXL / IL one-off Comfy queue runners and BSY matrix drains:

- `queue_checkpoint_matrix.py`, `queue_isolation_runs.py`, `queue_matrix_v2.py`, `queue_matrix_v3.py`
- Kay fluid/cum probes: `queue_kay_*.py`
- `queue_kira_to_kay_img2img.py`, `queue_mira_multi_lora_probe.py`
- `bsy_pro_drain.py`, `bsy_cast_world_drain.py`
- `board_prompt_log.py` (only used by Kay queue scripts)

## Still live (Krea / Atlas spine)

`run_focus_matrix.py`, `exercise_board.py`, `reconcile_miga_runs.py`, `act_sweep.py`, `atlas_*`, `gallery_*`, `matrix_out_cleanup.py`, and other non-`queue_*` CLIs under `scripts/`.

## Related archives

| Archive | Role |
|---------|------|
| [`pipeline-scripts-manifests/`](../../archive/retired_2026-11-28_pre-krea2/pipeline-scripts-manifests/) | Wave A — `nsfw_*` manifests + pony/sdxl/il catalog queues |
| [`pipeline-nsfw-challenges/`](../../archive/retired_2026-11-28_pre-krea2/pipeline-nsfw-challenges/) | `queue_nsfw_challenges.py`, scoreboard HTML, challenge viewer bat |

[`.70_NSFW_Pipeline/tests/Challenges/`](../../.70_NSFW_Pipeline/tests/Challenges/) PROMPTS JSON packs remain as **historical prompt corpora** only.

## Do not resurrect

Do not reference these paths as runnable on Krea-2. Matrix reruns use `run_focus_matrix.py` + `.75_Manual_Analysis/matrices/` specs.