---
id: learning-2026-05-24-miga-db-pipeline
type: learning
date: 2026-05-24
category: architecture
confidence: high
maturity: provisional
utility: 0.7
---

# Learning: dry_run guard via conn=None

## What We Learned

Pass `conn = miga.open_db() if not dry_run else None` at the top of a sweep function. Every DB call is then `if conn and run_id: miga.insert_run(...)` — no conditional branches inside the hot path, no DB file touched during dry-run.

## Why It Matters

Keeps dry-run parity with live runs at zero overhead. Pattern generalises to any optional side-effect sink (metrics, webhooks, DB).

## Source

miga.db pipeline wiring — act_sweep.py + ethnicity_sweep.py

---

# Learning: fetch_output_path timing window

## What We Learned

ComfyUI's /history/{prompt_id} endpoint may not have flushed outputs immediately after the generation completes. fetch_output_path silently returns None in that window. output_path ends up NULL in generation_runs for fast completions.

## Why It Matters

If output_path coverage matters, add a short retry loop (3× with 0.5s back-off) inside fetch_output_path before returning None.

## Source

miga.db pipeline — post-mortem advisory finding

---

# Learning: pos_text re-derivation in run_sweep

## What We Learned

When prompt strings are assembled inside a workflow-builder function and not returned, re-derive them from the same module-level constants before insert_run(). If the builder function is ever refactored, the re-derived strings will silently diverge from what ComfyUI received. Consider returning (prompt_id, pos_text, neg_text) from queue_prompt() instead.

## Why It Matters

Keeps the DB record faithful to what was actually generated, not a best-guess reconstruction.

## Source

miga.db pipeline — act_sweep.py wiring analysis
