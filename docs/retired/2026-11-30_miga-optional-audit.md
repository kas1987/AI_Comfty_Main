# Miga run store (optional audit trail)

**Date:** 2026-11-30  
**Policy:** Default **off** for new Comfy queues; historical DB read-only.

## Facts

- Canonical file: `D:\.000_AI\.80_DBs\pipeline\miga.db` (junction: `.70_NSFW_Pipeline/db/miga.db`)
- Last write observed: **2026-10-14**; **188** `generation_runs`, **0** `run_scores`
- Krea `Director Notes/queue_*.py` never wrote miga

## Live SoT (per portfolio decision)

1. **Matrices** — `GRADES.md`, `PICKS.json`, `MATRIX.json`, `LAST_RUN.json`
2. **Atlas** — persona identity, gallery review (`:8000`)
3. **Library** — `findings.jsonl` for promoted conclusions

## Harness behavior (2026-11-30+)

- `GenerationRuns(..., record_miga=False)` default — in-memory session only, no `miga.db` inserts, no run_index refresh from new rows
- Opt in: `--miga` on `run_focus_matrix.py`, `act_sweep.py`, `exercise_board.py`, `ethnicity_sweep.py`, `run_batch_throttle.py`, and `materialize_and_queue(..., record_miga=True)`
- `reconcile_miga_runs.py` — **manual only** for legacy rows; dropped from production spine docs
- `run_index.db` — **frozen** projection; hooks remain but see no new miga ids when default-off