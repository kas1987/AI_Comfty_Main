# Matrix scaffolds vs `run_focus_matrix.py`

**As of 2026-11-30.**

## Runtime SoT

| Role | CLI |
|------|-----|
| Parse `MATRIX.json`, compose runs, queue Comfy, Miga IDs | [`run_focus_matrix.py`](../.70_NSFW_Pipeline/scripts/run_focus_matrix.py) |
| Matrix spec on disk | `.75_Manual_Analysis/matrices/<board>/MATRIX.json` (+ `GRADES.md`, `SCORES.json` when reviewed) |

Nothing under `scripts/queue_*` or archived score importers should be used for new work.

```powershell
cd D:\.000_AI\.70_NSFW_Pipeline
python scripts/run_focus_matrix.py --list
python scripts/run_focus_matrix.py --matrix manual_analysis/matrices/<board>/MATRIX.json --queue
```

## `_gen_maja_kira_*` (scaffold only)

These scripts **regenerate** `MATRIX.json` and board `README.md`. They do not call Comfy. Checkpoints in the emitted JSON are **Pony-era** (historical boards); re-run only after retargeting weights in `MATRIX.json` to [`MODEL_HOSTS.md`](../MODEL_HOSTS.md) Krea paths.

| Script | Output board | Typical jobs | Notes |
|--------|----------------|-------------|--------|
| `_gen_maja_kira_t2_fun_acts.py` | `maja_kira_t2_fun_acts_board` | 72 | T2 L4/L5 fun acts, Maja+Kira triad |
| `_gen_maja_kira_t2_pleasure_looks.py` | `maja_kira_t2_pleasure_looks_board` | (see script) | IG/studio pleasure + cum looks; follows fun_acts board |
| `_gen_maja_kira_penthouse_editorial.py` | `maja_kira_penthouse_editorial_board` | (see script) | Penthouse glam + breast LoRA stack in JSON |
| `_gen_maja_kira_hang_teardrop.py` | `maja_kira_hang_teardrop_1p3_board` | 72 | Pendulous sag @1.3; encodes CRP/Ultra LoRA policy in JSON |

**Canonical workflow:** edit Python scaffold if the *structure* of the matrix changes → run script once → commit updated `MATRIX.json` if intentional → queue with `run_focus_matrix.py`.

## Other scaffolds (live)

| Script | Purpose |
|--------|---------|
| `_gen_kira_act_board.py` | Regenerate `kira_queen_act_prefs_board` from Atlas `character.json` |
| `_scaffold_type_book.py` | Type-coverage book scaffolding |
| `_gen_manual_*.py` | Emit Comfy workflow JSON for manual image edit lanes (not matrix batch) |

## Score import (retired)

Board-specific `_score_*.py` importers moved to archive — see [`docs/retired/2026-11-30_matrix-score-imports.md`](retired/2026-11-30_matrix-score-imports.md). Use harness score evidence APIs for new imports.