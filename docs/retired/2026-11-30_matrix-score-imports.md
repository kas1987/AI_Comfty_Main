# Matrix SCORES.json → Miga importers (lane G)

**Date:** 2026-11-30  
**Archive:** `archive/retired_2026-11-28_pre-krea2/pipeline-matrix-score-imports/`

One-off CLIs that pushed human review rows from board `SCORES.json` into Miga via `comfyui_harness.score_evidence`.

| Script | Board |
|--------|--------|
| `_score_breast_lora_screen.py` | `breast_lora_screen` |
| `_score_eth_latina_new_ckpts.py` | `eth_latina_new_ckpts` |
| `_score_eth_latina_sa_weighted.py` | `eth_latina_sa_weighted` |
| `_score_eth_skinlock_new_ckpts.py` | `eth_skinlock_new_ckpts` |
| `_score_eth_skinlock_top5.py` | `eth_skinlock_top5` |
| `_score_eth_ultrathin.py` | `eth_bare_ultrathin` (dry-run `--apply`) |
| `test_score_eth_ultrathin_import.py` | pytest for ultrathin importer |

## Live replacements

- New evidence: `scripts/sync_review_provenance.py`, harness `score_evidence.py`, Atlas/human review flows.
- Tests: `comfyui_harness/tests/test_score_evidence.py`, `scripts/tests/` (ultrathin test retired with script).

Board `SCORES.json` files remain under `.75_Manual_Analysis/matrices/` as historical review input.