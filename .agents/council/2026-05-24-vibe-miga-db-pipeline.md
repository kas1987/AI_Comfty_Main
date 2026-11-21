---
date: 2026-05-24
target: miga.db pipeline wiring
mode: quick-inline
---

## Complexity Analysis

| File | Key Function | Score | Rating |
|------|-------------|-------|--------|
| miga_client.py | fetch_output_path | A (5) | Simple |
| miga_client.py | insert_run | A (3) | Simple |
| act_sweep.py | run_sweep | C (16) | Complex (pre-existing) |
| act_sweep.py | iterate | C (13) | Complex (pre-existing) |
| ethnicity_sweep.py | run | C (19) | Complex (pre-existing) |
| sweep_batches.py | — | A (MI 74) | Simple |

miga_client.py MI: A (67.92). New code is clean.
C-grade sweep functions are pre-existing; miga wiring added ~8 lines per function but did not push into D territory.

## SQL Safety Check

- All SQL uses parameterized `?` placeholders for user/runtime data
- `status='running'` is a hardcoded SQL literal (not injectable)
- No string interpolation in any SQL statement
- PASS

## Test Pyramid

| Level | Status | Notes |
|-------|--------|-------|
| L0 | PASS | Both sweeps import cleanly; dry-run completes |
| L1 | WARN | No formal test file — smoke test was inline shell only |
| L2 | N/A | No cross-boundary integration needed |
| L3 | N/A | |

weighted_score: ~0.15 (L0 only, no test file)
WARN: no L1 test file for miga_client.py

## Council Verdict: WARN

### Findings

**WARN-1 — Connection not explicitly closed in sweep loops**
`conn = miga.open_db()` in `run_sweep()` and `run()` is never explicitly closed.
For SQLite WAL mode with a single writer, GC closes it safely. No data loss risk.
Fix (optional): wrap in `try/finally: conn.close()` or use a context manager.
Severity: minor / advisory

**WARN-2 — `fetch_output_path` bare except swallows all errors**
`except Exception: pass` returns None silently on any HTTP or parse failure.
This is by design — the caller treats None as "output path unknown" and updates DB with null.
No correctness risk; the run still records as completed/failed with null output_path.
Severity: informational (by design)

**WARN-3 — No formal L1 test file for miga_client.py**
Smoke tests were shell one-liners, not a `scripts/tests/test_miga_client.py`.
The test coverage is functionally adequate but doesn't integrate with pytest.
Fix (optional): create `scripts/tests/test_miga_client.py`.
Severity: advisory

**PASS — SQL injection**
All parameterized. Safe.

**PASS — dry_run guard**
`conn = None if dry_run else miga.open_db()` pattern is consistent in both sweeps.
Zero rows written on dry-run confirmed by test.

**PASS — status transitions**
pending → running → completed/failed lifecycle is correct.
`completed_at` only set in `update_done`. `comfyui_prompt_id` set in `update_queued`. Clean.

**PASS — checkpoint stored in metadata**
`meta = {"checkpoint": checkpoint, **(metadata or {})}` correctly folds checkpoint into the metadata JSON since `checkpoint_id` is an FK (not a text field) in the schema.

### Recommendation
WARN — advisory findings only. No blocking correctness issues. Safe to ship.
Optional follow-up: create test_miga_client.py and add conn.close() in finally blocks.
