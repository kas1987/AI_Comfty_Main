---
id: research-2026-05-24-miga-db-pipeline
type: research
date: 2026-05-24
---

# Research: Wire miga.db into the Generation Pipeline

**Backend:** inline  
**Scope:** D:/.000_AI/scripts/ — ComfyUI submission scripts, output handling, existing DB integration

## Summary

miga.db has a complete schema for tracking generation runs, scores, and iteration chains but zero rows. No existing pipeline script writes to it. The two primary sweep scripts (act_sweep.py, ethnicity_sweep.py) both follow the same pattern: build workflow → POST to ComfyUI /prompt → poll /history/{prompt_id} → done. Integration requires a thin `miga_client.py` helper wired into those two loops at ~3 points each.

## Key Files

| File | Purpose |
|------|---------|
| `scripts/act_sweep.py` | Primary integration target — 11 acts × N seeds, has run_sweep() loop |
| `scripts/ethnicity_sweep.py` | Primary integration target — 15 chars × 12 acts, has run() loop |
| `scripts/sweep_batches.py` | Orchestrates ethnicity_sweep batches; no ComfyUI calls itself |
| `scripts/run_batch.py` | Legacy standalone batch runner; simple, not the main pipeline |
| `scripts/db_helper.py` | Uses generations_tracker.db (different schema, different DB) — NOT miga.db |
| `scripts/build_generation_db.py` | Post-hoc file scanner → generations_tracker.db; not live tracking |

## Findings

### ComfyUI Submission Pattern (both sweep scripts)

```
act_sweep.py:320-332   queue_prompt(workflow) → POST /prompt → returns {"prompt_id": "..."}
act_sweep.py:335-348   wait_for_prompt(prompt_id) → polls GET /history/{prompt_id} until present
act_sweep.py:352-387   run_sweep() — main loop; appends {"act", "seed", "ok", "prompt_id"} to results[]

ethnicity_sweep.py:485-509  run() — same pattern; calls queue() and wait_done()
```

### Output Path Convention (inferred from SaveImage nodes)

- act_sweep: `SaveImage filename_prefix = "act_sweep/{act}_s{seed}"` → ComfyUI writes to `ComfyUI/output/act_sweep/{act}_s{seed}_00001_.png`
- ethnicity_sweep: `filename_prefix = "ethnicity_sweep_bsy/{char}_{act}_s{seed}"` → similar
- The ComfyUI `/history/{prompt_id}` response includes actual output filenames under `outputs[node_id]["images"]`; we should extract from there for accuracy.

### Existing DB Integration

- `generations_tracker.db` — post-hoc scanner, different schema (generations table: file_hash, file_path, checkpoint, prompt, rating). No live tracking. Not miga.db.
- **Zero sqlite3 imports in any pipeline script** (act_sweep, ethnicity_sweep, sweep_batches, run_batch)

### miga.db Schema — Integration Mapping

| Table | When to write |
|---|---|
| `generation_runs` | Insert BEFORE queue_prompt (status='pending'), update comfyui_prompt_id + status='running' after queue, update status='completed'/'failed' + output_path after wait |
| `run_scores` | After wait — can auto-score with ollama later; for now just a stub |
| `score_trajectories` | After each completed run in a session — track score progression |
| `checkpoint_compliance` | Not auto-populated; manual or separate audit script |
| `zimage_grades` | Keyed by output filename; populated by separate grading flow |

### Recommended Integration Points

**act_sweep.py `run_sweep()` (lines 352–387):**
1. Line 370 (before `pid = queue_prompt(wf)`): `run_id = miga.insert_run(act=act, seed=seed, pos=pos_text, neg=neg_text, ...)`
2. Line 379 (after pid returned): `miga.update_queued(run_id, pid)`
3. Line 381 (after `wait_for_prompt` returns): `miga.update_done(run_id, ok, output_path)`

**ethnicity_sweep.py `run()` (lines 493–509):**
Same 3 points, with `char_key` and `act_key` as context.

### Session Name

Both sweeps lack a concept of "session name" today. Recommend adding `--session` CLI arg (default: `strftime('%Y%m%d_%H%M%S')`) which gets stored in `generation_runs.session_name`.

## Recommendations

1. Create `scripts/miga_client.py` — module-level `open_db()` returning a connection, plus 3-4 helper functions. Keeps sweep scripts clean.
2. Wire `act_sweep.py` first (simpler, self-contained).
3. Wire `ethnicity_sweep.py` second (same pattern, adds char context).
4. Extract output path from `/history/{prompt_id}` response rather than inferring from prefix.
5. Auto-scoring (ollama) is separate scope — don't block on it; `run_scores` rows can be populated by a post-run script.
