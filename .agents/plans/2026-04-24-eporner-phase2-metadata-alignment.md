# Plan: Eporner Phase 2 — Metadata Alignment & Quality Filtering
**Date:** 2026-04-24  
**CWD:** D:/.000_AI  
**Goal:** Complete the post-extraction pipeline: process missing video, auto-apply category taxonomy tags to new training frames, link performers, filter low-quality frames from compilations, and produce a clean DB baseline.

Applied findings: none (greenfield pipeline, no registry)

---

## Context

Phase 1 (extraction) completed:
- 1,585 frames extracted from 13 Eporner videos → `D:/.000_AI/training/<category>/refs/`
- Videos moved to `training/<category>/videos/`
- `_ACT_SUMMARY.txt` written per category with performers + WAN/SDXL/PONY prompts
- DB indexed: 4,216 total frames in `scene_taxonomy.db`

**Gaps to close:**
1. PB Goon Wall not processed (too old for --days 3 window)
2. New training frames have 0 taxonomy tags — category-level auto-tags not applied
3. `model_frame_linker.py` not run on training path frames → performer tags missing for Alina Lopez, Ashley Adams
4. Compilation categories (goon, cumshot_facial) contain transition frames (<60KB) inflating counts
5. Scores are 0.0 for all new categories — need recompute after tagging

---

## Files Touched

| File | Access | Notes |
|------|--------|-------|
| `scripts/eporner_ingest.py` | read | run --days 30 to pick up Goon Wall |
| `scripts/auto_tag_categories.py` | write | NEW — applies category default tags to untagged frames |
| `scripts/model_frame_linker.py` | read | run --run to propagate performer identity |
| `scripts/scene_taxonomy_db.py` | read | run --stats after all tagging |
| `.agents/results/scene_taxonomy.db` | write | tags + scores written by all scripts |
| `training/goon/refs/` | write | quality filter deletes sub-60KB frames |
| `training/cumshot_facial/refs/` | write | quality filter deletes sub-60KB frames |

---

## Wave 1 — Parallel (no dependencies)

### Issue 1.1: Process missing Goon Wall video
- **What:** Run `eporner_ingest.py --days 30 --no-move` — finds PB Goon Wall (still in Downloads), extracts frames, indexes into DB, generates `training/goon/videos/` move
- **Files:** `scripts/eporner_ingest.py`, `training/goon/`
- **Acceptance:** `training/goon/videos/` contains Goon Wall .mp4, `training/goon/refs/` has ~80-120 new frames

### Issue 1.2: Quality filter — purge transition frames from compilations
- **What:** Delete JPG frames < 60KB in `training/goon/refs/` and `training/cumshot_facial/refs/` — these are beat-sync transitions, text overlays, dark scenes
- **Files:** `training/goon/refs/`, `training/cumshot_facial/refs/`
- **Acceptance:** No .jpg files under 60KB remain in those two folders; count logged before/after

---

## Wave 2 — After Wave 1

### Issue 2.1: Write and run auto_tag_categories.py
- **What:** For each category in `training/`, find all untagged `ref_frame` records in `scene_taxonomy.db`, apply the default taxonomy terms defined in `eporner_ingest.py::ACT_DATA[category]["taxonomy"]`, mark tagger='auto_category'
- **Files:** `scripts/auto_tag_categories.py` (new), `scene_taxonomy.db`
- **Acceptance:** Zero `ref_frame` rows with 0 `frame_tag` records in training categories; `--stats` shows tagged = total for all training cats

### Issue 2.2: Run model_frame_linker
- **What:** `python model_frame_linker.py --run` — links all frames to performer records in `models.db`; propagates `model:Alina Lopez`, `model:Ashley Adams` etc. tags to training frames
- **Files:** `scene_taxonomy.db` (frame_model + frame_tag tables)
- **Acceptance:** `--stats` shows Alina Lopez (270 frames), Ashley Adams (93 frames) matched; match rate > 40%

---

## Wave 3 — After Wave 2

### Issue 3.1: Recompute all frame scores
- **What:** Call `recompute_score()` for every frame that now has tags but still has `total_score=0` — this fills in camera_intimacy, act_explicitness, total_score
- **Files:** `scene_taxonomy.db`
- **Acceptance:** `--stats` shows non-zero avg_score for cumwalk, blowbang_bukkake, cumshot_facial

### Issue 3.2: Generate final stats report
- **What:** Run `scene_taxonomy_db.py --stats` and `--top 20 --cat blowbang_bukkake`, `--top 20 --cat cumwalk` for review
- **Files:** stdout only
- **Acceptance:** Top-20 lists show meaningful score differentiation

---

## Execution Order

```
Wave 1:  [1.1 Goon Wall] || [1.2 Quality filter]
Wave 2:  [2.1 auto_tag]  || [2.2 model_frame_linker]  (after Wave 1)
Wave 3:  [3.1 recompute] → [3.2 stats]                (after Wave 2)
```

---

## Planning Rules Compliance

| Rule | Status | Justification |
|------|--------|---------------|
| PR-001 Mechanical enforcement | N/A | No automated gates required |
| PR-002 External validation | N/A | Local DB operations only |
| PR-003 Feedback loops | Satisfied | --stats at Wave 3 provides feedback |
| PR-004 Separation | Satisfied | tagging, linking, scoring are separate scripts |
| PR-005 Process gates | N/A | All T1-T3 operations |
| PR-006 Cross-layer consistency | Satisfied | All writes target same scene_taxonomy.db |
| PR-007 Phased rollout | N/A | Local pipeline, not a deployment |

---

## Post-Completion State

After Wave 3:
- All 1,585+ training frames have category taxonomy tags
- All recognizable performers linked (Artemis Carmona, Cas Summer, Alina Lopez, Ashley Adams)
- Quality-filtered refs in goon + cumshot_facial (no transition frames)
- Scores computed — top frames identifiable by `--top N --cat <cat>`
- Ready for: manual spot-review of top frames, LORA training dataset selection, ComfyUI I2V batching
