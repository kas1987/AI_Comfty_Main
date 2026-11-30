# Manual analysis — data reliance

**Surface:** `D:\.000_AI\.75_Manual_Analysis\` (junction: `.70_NSFW_Pipeline/manual_analysis/`).  
**Policy:** [`docs/retired/2026-11-30_manual-analysis-surface.md`](retired/2026-11-30_manual-analysis-surface.md).

## Quick answers

| Question | SoT | Not SoT |
|----------|-----|---------|
| What prompt recipe is current for Krea stills? | `cookbooks/checkpoints/krea2_turbo/PLAYBOOK.md`, promoted rows in `.70_NSFW_Pipeline/library/findings.jsonl` | Pony/CRP playbook defaults without Krea retarget |
| What did we grade for board X? | `matrices/<board>/GRADES.md`, `PICKS.json` | `SCORES.json` alone after score-importer retirement |
| How do I queue a board? | `run_focus_matrix.py` + board `MATRIX.json` | `_gen_*` scripts, retired `queue_*` pipeline scripts, Director Notes for matrix-scale batches |
| Fast Krea pilot without matrix harness? | `krea2_turbo/Director Notes/queue_*.py` | Pony `manual_analysis/workflows` CRP defaults |
| Ethnicity / act sweep closeout? | New batches: `act_sweep.py` / `ethnicity_sweep.py` + sweep BATCH markdown | `archive/.01_OUT/*` without linkage in `ARCHIVE_EVIDENCE_MAP.md` |

## Path module

```python
from pathlib import Path
# scripts/db_paths.py
MANUAL_ANALYSIS = HUB_ROOT / ".75_Manual_Analysis"
```

Never hardcode both `.75_` and `manual_analysis/` in new code.

## Related tracked docs

- [`MATRIX_SCAFFOLD_AND_SCORE.md`](MATRIX_SCAFFOLD_AND_SCORE.md) — scaffold scripts vs runtime CLI  
- [`CURRENT_STACK.md`](CURRENT_STACK.md) — production surfaces  
- [`MODEL_HOSTS.md`](../MODEL_HOSTS.md) — checkpoint paths for retargeting `MATRIX.json`