# Matrix Seeding Hub retirement

**Date:** 2026-11-30  
**Retired:** HTTP cockpit on `127.0.0.1:8791` (`matrix_seed_hub.py serve`, `hub_server.py`, `scripts/hub_ui/`).

## Archive on disk

```
archive/retired_2026-11-30_matrix-seeding-hub/pipeline/
  scripts/matrix_seed_hub.py          # full server entry (pre-retirement)
  scripts/matrix_seed_hub.html
  scripts/exercise_board.html
  scripts/hub_ui/
  comfyui_harness/hub_server.py
  comfyui_harness/tests/test_hub_server.py
```

`archive/` is git-ignored; this file is the tracked index.

## Replacements

| Former Hub feature | Use instead |
|--------------------|-------------|
| Ensure Comfy | `.00_Starter_BATs/ensure_comfyui_art.py` or `Start_ComfyUI_Art.bat` |
| Runs / matrix queue | `run_focus_matrix.py`, `run_batch_throttle.py`, `act_sweep.py` |
| Prompt exercises | `exercise_board.py` (CLI) |
| Miga completion sync (was background while Hub ran) | `reconcile_miga_runs.py --apply` after batches, or `--wait` on matrix runners |
| LoRA catalog browse | `ComfyUI-Art/library/loras.json`, `python ComfyUI-Art/scripts/lora_library.py` |
| Run / gallery review | Atlas Viewer `:8000` |
| One-click local stack | `.00_Starter_BATs/Start_Matrix_Stack.bat` (Comfy only; no `:8791`) |

## Kept (not retired)

Library modules still used by CLIs and tests: `hub_catalog.py`, `hub_notes.py`, `hub_runs.py`, `hub_indexes.py`, `comfy_runtime.py`, `matrix_facets.py`.

## Do not resurrect

Do not re-point agents or launchers at `:8791`. Stubs print this doc and exit non-zero.