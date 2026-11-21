# Pipeline Architectural Fixes
_2026-04-24 — CPA/Architectural alignment: 4 correctness and integrity issues_

## Context

The asset pipeline (scene_extract → score_by_act → frame_selector) has a clean
composable structure. Four specific violations of that structure were identified.
This plan addresses them in dependency order.

## Baseline Audit

| Item | Current state |
|------|--------------|
| Tagged frames (frame_tag rows) | 4,461 — scores OVERWRITTEN by --force |
| frame_model rows | 960 — linker has run; partial coverage |
| training_job table | Does not exist |
| act_lora_score col | Added 2026-04-24, backfilled |
| total_score sourcing | Mixed: tag-derived + act-baseline, indistinguishable |

## Applied findings
none

---

## Issues

### Issue 1 — CRITICAL: --force overwrites tag-derived scores
**Status: Active data corruption. Must fix first.**

`score_by_act.py --force` updated ALL 4,461 tagged frames with act-baseline values,
discarding scores derived from human-verified `frame_tag` rows. The data hierarchy
is inverted: automated guesses now override ground truth.

**Root cause:** No guard in `score_by_act.py` checks for existing `frame_tag` rows
before writing to `frame_score`. The `--force` flag has no concept of "tagged" vs
"untagged."

**Fix (two parts):**

1a. Patch `score_by_act.py`:
- In `score_frames()`, before adding a frame to the `updates` list, query
  `SELECT COUNT(*) FROM frame_tag WHERE frame_id = ?`
- Skip the frame if count > 0 AND `--override-tags` is NOT set
- Rename `--force` semantics: `--force` re-scores untagged frames even if score > 0;
  `--override-tags` additionally allows overwriting tagged frames
- Add `score_source TEXT` column to track provenance: 'act_baseline' | 'tag_derived'

1b. Re-run tag-based scoring for the 4,461 overwritten frames:
- `scene_taxonomy_db.py` has `recompute_score(conn, frame_id)` at line 314
- Run `python scene_taxonomy_db.py --recompute-tagged` to restore correct scores

**Files:** `score_by_act.py`, `scene_taxonomy_db.py`

---

### Issue 2 — frame_model is partially populated, frame_selector JOIN may fail silently

`model_frame_linker.py --run` has been executed (960 rows). But:
- Coverage: 960 / total frames = unknown match rate — linker may have low hit rate
  if `models.db` entries don't match eporner filename token patterns
- `frame_selector.py --performer` filter: the JOIN `frame_model fm ON rf.frame_id = fm.frame_id`
  is correct but returns 0 rows silently if the performer isn't in `frame_model`
  (no warning emitted)

**Fix:**
- Run `model_frame_linker.py --stats` to verify match rate and per-performer coverage
- Add a warning to `frame_selector.py cmd_select()` when `--performer` is specified
  but 0 rows returned from the frame_model JOIN — print the top 5 model_name values
  in frame_model as a hint
- Run `model_frame_linker.py --run` after each new batch of scene_extract to keep
  coverage current

**Files:** `frame_selector.py`, operational procedure

---

### Issue 3 — No training job audit trail in DB

Jobs exist as directories on disk (`training/jobs/*/`) with `_JOB_SUMMARY.txt` but
no DB record. Cannot answer: which frames went into job X, has frame Y been used
before, which jobs used --mode act vs character.

**Fix — new schema (add to scene_taxonomy.db):**

```sql
CREATE TABLE IF NOT EXISTS training_job (
    job_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    job_name    TEXT UNIQUE NOT NULL,       -- matches directory name
    act         TEXT,
    performer   TEXT,
    model_type  TEXT,                       -- lora | checkpoint | i2v
    lora_mode   TEXT,                       -- character | act
    frame_count INTEGER,
    created_at  TEXT DEFAULT (datetime('now')),
    job_dir     TEXT                        -- absolute path to staging dir
);

CREATE TABLE IF NOT EXISTS job_frame (
    job_id    INTEGER NOT NULL REFERENCES training_job(job_id),
    frame_id  INTEGER NOT NULL REFERENCES ref_frame(frame_id),
    PRIMARY KEY (job_id, frame_id)
);

CREATE INDEX IF NOT EXISTS idx_job_frame_frame ON job_frame(frame_id);
```

**Fix — `frame_selector.py` update:**
- After staging files to disk, INSERT one `training_job` row + N `job_frame` rows
- Add `--list-jobs` command to frame_selector that queries training_job with
  frame counts and score summaries

**Files:** `frame_selector.py`, `scene_taxonomy_db.py` (schema constant)

---

### Issue 4 — Act baseline scores are global, not per-video

All frames of the same act + similar file size get identical scores. A 4K Abella
Danger anal frame and a 720p unknown-source anal frame score identically at 4.35.

**Fix — three-tier video quality signal:**

Extract from filename (already present in eporner filenames):
- `_2160` or `_4K` in stem → `resolution_tier = 1.0`
- `_1440` → `resolution_tier = 0.9`
- `_1080` → `resolution_tier = 0.75`
- `_720` or no marker → `resolution_tier = 0.6`

Performer rank signal (from `frame_model` JOIN):
- If `frame_model.confidence >= 0.9` (exact match to known performer) → `performer_signal = 1.0`
- If `confidence >= 0.7` (partial match) → `performer_signal = 0.85`
- No match → `performer_signal = 0.7`

Revised `iq_from_size()` → `iq_score()` function:
```python
def iq_score(size_kb, filename, frame_id, conn=None) -> float:
    base = iq_from_size(size_kb)           # existing size proxy
    res_tier = resolution_tier(filename)    # NEW: from filename tokens
    perf_signal = performer_signal(frame_id, conn) if conn else 0.85  # NEW
    return round(base * res_tier * perf_signal, 2)
```

This produces within-act score spread without requiring manual tagging.

**Files:** `score_by_act.py`

---

## Wave Structure

```
Wave 1 (fix active data corruption — no deps):
  Task 1a: Patch score_by_act.py with tag-guard + --override-tags + score_source column
  Task 1b: Add --recompute-tagged to scene_taxonomy_db.py; run it to restore 4,461 scores

Wave 2 (performer linkage + audit trail — depends on Wave 1 being stable):
  Task 2a: Run model_frame_linker.py --stats; fix frame_selector silent failure
  Task 2b: Add training_job + job_frame schema; update frame_selector to write audit rows

Wave 3 (per-video quality signal — depends on frame_model populated from Wave 2):
  Task 3:  Extend score_by_act.py with resolution_tier + performer_signal
           Re-run score_by_act.py --force (with tag-guard in place) to update scores
```

## File Dependency Matrix

| Task | File | Access | Notes |
|------|------|--------|-------|
| 1a | score_by_act.py | write | add tag guard, --override-tags, score_source |
| 1b | scene_taxonomy_db.py | write | add --recompute-tagged command |
| 1b | scene_taxonomy.db | write | UPDATE frame_score for 4,461 tagged frames |
| 2a | frame_selector.py | write | add performer-not-found warning |
| 2b | scene_taxonomy_db.py | write | add training_job + job_frame DDL |
| 2b | frame_selector.py | write | INSERT audit rows after staging |
| 2b | scene_taxonomy.db | write | CREATE training_job, job_frame tables |
| 3  | score_by_act.py | write | add iq_score(), resolution_tier(), performer_signal() |
| 3  | scene_taxonomy.db | write | UPDATE frame_score with new iq values |

## Verification

After Wave 1:
- `python score_by_act.py --stats` → tagged frames show higher scores than act baselines
- `python score_by_act.py --dry-run` → tagged frames excluded from update list

After Wave 2:
- `python frame_selector.py --performer "Abella Danger" --act anal --dry-run` → returns frames
- `python frame_selector.py --act cumshot_facial --n 10` → inserts training_job row in DB

After Wave 3:
- Same act, 4K source frames score visibly higher than 1080p source frames
- `python score_by_act.py --stats` shows score spread within each act category
