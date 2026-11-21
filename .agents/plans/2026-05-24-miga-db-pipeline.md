---
created: 2026-05-24
status: active
complexity: standard
estimated_waves: 3
goal: wire miga.db into the generation pipeline
---

# Plan: Wire miga.db into the Generation Pipeline

## Context

`miga.db` at `D:/.000_AI/miga.db` has a complete 7-table schema for tracking ComfyUI generation runs, scores, and iteration chains — but all tables have 0 rows. No pipeline script currently writes to it.

The two active sweep scripts (`act_sweep.py`, `ethnicity_sweep.py`) follow the same ComfyUI submission pattern: build workflow → POST `/prompt` → poll `/history/{prompt_id}`. This is the integration surface.

**Applied findings:** none

## Files to Modify

| File | Action | LOC delta |
|------|--------|-----------|
| `scripts/miga_client.py` | CREATE | +~80 |
| `scripts/act_sweep.py` | MODIFY | +~25 |
| `scripts/ethnicity_sweep.py` | MODIFY | +~25 |

**Baseline:**
- `act_sweep.py`: 458 LOC
- `ethnicity_sweep.py`: 526 LOC

## Boundaries

**In scope:**
- `generation_runs` table: insert/update lifecycle (pending → running → completed/failed)
- `comfyui_prompt_id`, `output_path` capture
- `--session` CLI arg on both sweep scripts
- Output path extraction from `/history/{prompt_id}` response

**Out of scope:**
- `run_scores`, `score_trajectories`, `prompt_iterations` tables (separate task)
- `checkpoint_compliance`, `zimage_grades` (separate task)
- Auto-scoring via ollama
- `run_batch.py` (legacy, low-traffic)
- `sweep_batches.py` (delegates to ethnicity_sweep, no direct changes needed)

---

## Implementation

### Issue 1 — Create `scripts/miga_client.py`

**Wave 1.** New module. No dependencies.

**File:** `D:/.000_AI/scripts/miga_client.py`

```python
import sqlite3
import json
import urllib.request
from pathlib import Path
from datetime import datetime, timezone

MIGA_DB = Path(__file__).resolve().parent.parent / "miga.db"
COMFY_URL = "http://127.0.0.1:8188"

def open_db(path=None) -> sqlite3.Connection:
    """Return an open connection to miga.db with WAL mode."""
    p = path or MIGA_DB
    conn = sqlite3.connect(str(p))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn

def insert_run(conn, *, checkpoint: str, lora_stack: list, positive_prompt: str,
               negative_prompt: str, seed: int, cfg_scale: float, steps: int,
               sampler: str, session_name: str, run_name: str,
               metadata: dict | None = None) -> int:
    """Insert a pending run row; return its id."""
    cur = conn.execute(
        """INSERT INTO generation_runs
           (run_name, lora_stack, positive_prompt, negative_prompt,
            seed, cfg_scale, steps, sampler, session_name, metadata,
            status)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (
            run_name,
            json.dumps(lora_stack),
            positive_prompt,
            negative_prompt,
            seed,
            cfg_scale,
            steps,
            sampler,
            session_name,
            json.dumps(metadata) if metadata else None,
            "pending",
        ),
    )
    conn.commit()
    return cur.lastrowid

def update_queued(conn, run_id: int, comfyui_prompt_id: str) -> None:
    """Mark run as running with its ComfyUI prompt_id."""
    conn.execute(
        "UPDATE generation_runs SET comfyui_prompt_id=?, status='running' WHERE id=?",
        (comfyui_prompt_id, run_id),
    )
    conn.commit()

def update_done(conn, run_id: int, ok: bool, output_path: str | None = None) -> None:
    """Mark run completed or failed, record output path and completion time."""
    conn.execute(
        """UPDATE generation_runs
           SET status=?, completed_at=?, output_path=?
           WHERE id=?""",
        (
            "completed" if ok else "failed",
            datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            output_path,
            run_id,
        ),
    )
    conn.commit()

def fetch_output_path(prompt_id: str, comfy_url: str = COMFY_URL) -> str | None:
    """Query ComfyUI /history/{prompt_id} and extract the first image filename."""
    try:
        with urllib.request.urlopen(f"{comfy_url}/history/{prompt_id}", timeout=10) as r:
            history = json.loads(r.read())
        entry = history.get(prompt_id, {})
        for node_data in entry.get("outputs", {}).values():
            images = node_data.get("images", [])
            if images:
                img = images[0]
                return f"{img.get('subfolder', '')}/{img['filename']}".lstrip("/")
    except Exception:
        pass
    return None
```

**Acceptance criteria:**
- `open_db()` connects to miga.db without error
- `insert_run(...)` → row appears in `generation_runs` with `status='pending'`
- `update_queued(conn, id, pid)` → `status='running'`, `comfyui_prompt_id` set
- `update_done(conn, id, True, path)` → `status='completed'`, `output_path` set

---

### Issue 2 — Wire `act_sweep.py`

**Wave 2.** Depends on Issue 1.

**File:** `D:/.000_AI/scripts/act_sweep.py`

**Changes:**

1. **Add import** (after existing imports, line ~11):
   ```python
   import miga_client as miga
   ```

2. **Modify `run_sweep()` signature** (line 352):
   ```python
   def run_sweep(acts: list[str], seeds: list[int], dry_run=False, session_name: str = ""):
   ```

3. **Add conn open** at top of `run_sweep()` body (after `OUT_DIR.mkdir`, line ~354):
   ```python
   conn = miga.open_db() if not dry_run else None
   ```

4. **Before `pid = queue_prompt(wf)` (currently line 378) — insert pending run:**
   ```python
   act_data = ACT_PROMPTS[act]
   pos_text = f"{QUALITY}, {CHARACTER}, {act_data['pos']}, {CAMERA}"
   neg_text = f"{NEG_BASE}, {act_data['neg']}"
   run_id = None
   if conn:
       run_id = miga.insert_run(
           conn,
           checkpoint=CKPT,
           lora_stack=[l[0] for l in LORAS_ALWAYS + ACT_LORAS[act]],
           positive_prompt=pos_text,
           negative_prompt=neg_text,
           seed=seed,
           cfg_scale=CFG,
           steps=STEPS,
           sampler=SAMPLER,
           session_name=session_name,
           run_name=label,
       )
   ```
   > Note: `pos_text`/`neg_text` are already computed in `build_workflow()` — extract them before the call or re-derive here. Simplest: re-derive inline (same logic, trivial cost).

5. **After `pid` is confirmed (after line 381 `if not pid`) — update queued:**
   ```python
   if conn and run_id:
       miga.update_queued(conn, run_id, pid)
   ```

6. **After `ok = wait_for_prompt(pid)` (after line 383) — update done:**
   ```python
   output_path = miga.fetch_output_path(pid) if ok else None
   if conn and run_id:
       miga.update_done(conn, run_id, ok, output_path)
   ```

7. **Add `--session` arg to argparse** (in `__main__` block):
   ```python
   parser.add_argument("--session", default="", help="Session name tag stored in miga.db")
   ```
   Pass to `run_sweep(args.acts, args.seeds, dry_run=args.dry_run, session_name=args.session)`.

**Acceptance criteria:**
- `python act_sweep.py --dry-run` completes without error (conn=None path)
- After a live run: `SELECT * FROM generation_runs` shows rows with correct act/seed/status

---

### Issue 3 — Wire `ethnicity_sweep.py`

**Wave 2.** Depends on Issue 1. Parallel with Issue 2 (different file).

**File:** `D:/.000_AI/scripts/ethnicity_sweep.py`

**Changes:**

1. **Add import** (after existing imports, line ~13):
   ```python
   import miga_client as miga
   ```

2. **Modify `run()` signature** (line 485):
   ```python
   def run(chars, acts, seeds, dry_run=False, session_name: str = ""):
   ```

3. **Add conn open** after `OUT_DIR.mkdir` (line ~486):
   ```python
   conn = miga.open_db() if not dry_run else None
   ```

4. **Before `pid = queue(wf)` (currently line 504):**
   ```python
   char_data = CHARACTERS[char_key]
   act_data = ACTS[act_key]
   run_id = None
   if conn:
       run_id = miga.insert_run(
           conn,
           checkpoint=CKPT,
           lora_stack=[l[0] for l in (LORAS_ALWAYS + act_data.get("loras", []))],
           positive_prompt=act_data.get("pos", ""),
           negative_prompt=act_data.get("neg", ""),
           seed=seed,
           cfg_scale=CFG,
           steps=STEPS,
           sampler=SAMPLER,
           session_name=session_name,
           run_name=label,
           metadata={"char": char_key, "act": act_key},
       )
   ```

5. **After `pid` check (after line 506):**
   ```python
   if conn and run_id:
       miga.update_queued(conn, run_id, pid)
   ```

6. **Replace the final print line (line 509) with:**
   ```python
   ok = wait_done(pid)
   output_path = miga.fetch_output_path(pid) if ok else None
   if conn and run_id:
       miga.update_done(conn, run_id, ok, output_path)
   print(" ✓" if ok else " TIMEOUT")
   ```

7. **Add `--session` arg to argparse + pass to `run()` call.**

**Acceptance criteria:**
- `python ethnicity_sweep.py --dry-run` completes without error
- After a live run: rows in `generation_runs` include `char`/`act` in metadata JSON

---

### Issue 4 — Smoke Test

**Wave 3.** Depends on Issues 2 and 3.

**Steps:**
1. `python scripts/act_sweep.py --acts blowjob --seeds 6000 --dry-run` → verify no crash, no DB writes
2. `python -c "import sys; sys.path.insert(0,'D:/.000_AI/scripts'); import miga_client as m; conn=m.open_db(); rid=m.insert_run(conn, checkpoint='test', lora_stack=[], positive_prompt='test', negative_prompt='', seed=1, cfg_scale=7.0, steps=10, sampler='euler', session_name='smoke', run_name='smoke_test'); m.update_queued(conn,rid,'fake-pid'); m.update_done(conn,rid,True,'act_sweep/smoke_test_00001_.png'); print('run_id:', rid)"`
3. `sqlite3 D:/.000_AI/miga.db "SELECT id, run_name, status, output_path FROM generation_runs"`
4. Verify row shows `status='completed'`, `output_path` set

**Acceptance criteria:**
- Smoke test row visible in DB with all fields populated
- `--dry-run` produces zero DB rows

---

## File Dependency Matrix

| Task | File | Access | Notes |
|------|------|--------|-------|
| Issue 1 | `scripts/miga_client.py` | write | new file |
| Issue 1 | `miga.db` | read/write | open_db connects to it |
| Issue 2 | `scripts/act_sweep.py` | write | modify run_sweep + __main__ |
| Issue 2 | `scripts/miga_client.py` | read | import dependency |
| Issue 3 | `scripts/ethnicity_sweep.py` | write | modify run + __main__ |
| Issue 3 | `scripts/miga_client.py` | read | import dependency |
| Issue 4 | `scripts/act_sweep.py` | read | smoke test |
| Issue 4 | `scripts/miga_client.py` | read | smoke test |
| Issue 4 | `miga.db` | read/write | verify rows |

**Conflicts:** Issues 2 and 3 write different files — no conflict. Both read miga_client.py (read-only, no conflict).

---

## Execution Order

```
Wave 1: Issue 1 (create miga_client.py)
Wave 2: Issue 2 (wire act_sweep.py) ∥ Issue 3 (wire ethnicity_sweep.py)
Wave 3: Issue 4 (smoke test)
```

---

## Planning Rules Compliance

| Rule | Status | Justification |
|------|--------|---------------|
| PR-001 Mechanical enforcement | N/A | No automated gates added in this change |
| PR-002 External validation | N/A | No external APIs beyond ComfyUI already present |
| PR-003 Feedback loops | PASS | run_sweep returns results[]; miga_client captures status |
| PR-004 Separation | PASS | miga_client is separate from sweep logic |
| PR-005 Process gates | PASS | dry_run=True bypasses all DB writes |
| PR-006 Cross-layer consistency | PASS | miga.db schema pre-exists; no schema changes |
| PR-007 Phased rollout | PASS | dry_run flag preserves existing behavior |

---

## Verification

```bash
# After Wave 3 completes:
python -c "
import sys; sys.path.insert(0, 'D:/.000_AI/scripts')
import miga_client as m
conn = m.open_db()
rows = conn.execute('SELECT run_name, status, comfyui_prompt_id, output_path FROM generation_runs LIMIT 5').fetchall()
for r in rows: print(dict(r))
"
```

Expected output: rows with `status='completed'` or `status='failed'`, `comfyui_prompt_id` set, `output_path` set for completed runs.
