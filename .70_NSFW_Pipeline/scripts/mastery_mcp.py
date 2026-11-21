"""
mastery_mcp.py — MCP server for the Golden Seed Mastery Loop.

Exposes mastery state as Claude Desktop tools so any session can
query status, trigger batches, record results, and retrieve gold seeds.

Register in claude_desktop_config.json:
{
  "mcpServers": {
    "mastery": {
      "command": "python",
      "args": ["D:\\.000_AI\\scripts\\mastery_mcp.py"]
    }
  }
}
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    raise SystemExit("pip install mcp")

try:
    import yaml
except ImportError:
    raise SystemExit("pip install pyyaml")

from db_paths import MASTERY_DB as MASTERY_DB_PATH

CONFIG_PATH = Path(__file__).resolve().parent / "pipeline_config.yaml"

mcp = FastMCP("mastery")


def _open_db():
    from mastery_db import init_db

    path = init_db(MASTERY_DB_PATH)
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    return conn


@mcp.tool()
def get_mastery_status():
    """Return dashboard: active/gold/retired candidate counts, total attempts, per-act breakdown."""
    conn = _open_db()
    status_rows = conn.execute(
        "SELECT status, COUNT(*) as n FROM candidates GROUP BY status"
    ).fetchall()
    total_attempts = conn.execute(
        "SELECT COUNT(*) FROM attempts WHERE status='scored'"
    ).fetchone()[0]
    gold_count = conn.execute("SELECT COUNT(*) FROM gold_library").fetchone()[0]

    lines = ["=== Mastery Loop Status ==="]
    for r in status_rows:
        lines.append(f"  {r['status']:<10} {r['n']:>4} candidates")
    lines.append(f"  {'attempts':<10} {total_attempts:>4} total scored")
    lines.append(f"  {'gold lib':<10} {gold_count:>4} entries")

    act_rows = conn.execute(
        "SELECT act, status, COUNT(*) as n FROM candidates GROUP BY act, status ORDER BY act"
    ).fetchall()
    by_act: dict = {}
    for r in act_rows:
        by_act.setdefault(r["act"], {})[r["status"]] = r["n"]
    lines.append("\n=== By Act ===")
    for act, states in sorted(by_act.items()):
        parts = " ".join(f"{s}={n}" for s, n in states.items())
        lines.append(f"  {act:<15} {parts}")

    conn.close()
    return "\n".join(lines)


@mcp.tool()
def get_next_batch(act: str = "", ethnicity: str = "", n: int = 5):
    """Return the next N candidates to generate and score.

    Args:
        act: Optional act filter (facial, creampie, doggy, etc.)
        ethnicity: Optional ethnicity filter (latina, asian, black, white, indian, middle_eastern)
        n: Number of candidates (default 5; generates n×2 images)
    """
    from mastery_loop import get_next_candidates

    conn = _open_db()
    candidates = get_next_candidates(
        conn, n, act=act or None, ethnicity=ethnicity or None
    )
    conn.close()
    if not candidates:
        return "No active candidates — run 'seed' or 'add' first."
    lines = [
        f"Next batch: {len(candidates)} candidates × 2 seeds = {len(candidates) * 2} images\n"
    ]
    for c in candidates:
        lines.append(
            f"[{c['id']}] {c['act']} × {c['ethnicity']} × {c['prompt_key']}"
            f"  seeds={c['seed1']},{c['seed2']}  attempts={c['total_attempts']}"
        )
        lines.append(f"    pos: {c['positive_fragment'][:100]}")
    return "\n".join(lines)


@mcp.tool()
def run_next_batch(act: str = "", ethnicity: str = "", dry_run: bool = False):
    """Trigger generation + scoring of the next batch (5 candidates × 2 seeds = 10 images).

    Args:
        act: Optional act filter.
        ethnicity: Optional ethnicity filter.
        dry_run: Preview only — no generation or scoring.
    """
    from mastery_loop import run_batch

    conn = _open_db()
    result = run_batch(
        conn, act=act or None, ethnicity=ethnicity or None, dry_run=dry_run
    )
    conn.close()
    if not result:
        return "No candidates to run or ComfyUI not reachable."
    lines = [f"Batch {result.get('batch_id', '?')} complete"]
    lines.append(f"  scored: {result.get('scored', 0)}")
    if result.get("promoted"):
        lines.append("  GOLD promoted:")
        for p in result["promoted"]:
            lines.append(
                f"    {p['act']}×{p['ethnicity']}×{p['key']} avg={p['avg']:.1f}"
            )
    if result.get("retired"):
        lines.append("  RETIRED:")
        for r in result["retired"]:
            lines.append(f"    {r['act']}×{r['ethnicity']}×{r['key']} — {r['reason']}")
    return "\n".join(lines)


@mcp.tool()
def record_manual_scores(batch_id: str, scores_json: str):
    """Record manually-reviewed scores for a batch (when auto-scoring is not used).

    Args:
        batch_id: The batch_id from get_next_batch or run_next_batch.
        scores_json: JSON list of {candidate_id, seed, score, img_path?} dicts.
    """
    from mastery_loop import record_batch_scores

    try:
        scores = json.loads(scores_json)
    except Exception as e:
        return f"Invalid JSON: {e}"
    conn = _open_db()
    summary = record_batch_scores(conn, batch_id, scores)
    conn.close()
    lines = ["Scores recorded."]
    if summary["promoted"]:
        lines.append(f"GOLD: {summary['promoted']}")
    if summary["retired"]:
        lines.append(f"RETIRED: {summary['retired']}")
    lines.append(f"Updated: {len(summary['updated'])} candidates")
    return "\n".join(lines)


@mcp.tool()
def get_gold_library(act: str = "", ethnicity: str = ""):
    """Return all gold seeds — proven act×ethnicity combinations with full re-gen params.

    Args:
        act: Optional act filter.
        ethnicity: Optional ethnicity filter.
    """
    conn = _open_db()
    q = "SELECT * FROM gold_library"
    params: list = []
    filters = []
    if act:
        filters.append("act=?")
        params.append(act)
    if ethnicity:
        filters.append("ethnicity=?")
        params.append(ethnicity)
    if filters:
        q += " WHERE " + " AND ".join(filters)
    q += " ORDER BY avg_score DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    if not rows:
        return "No gold seeds yet — keep running batches."
    lines = []
    for r in rows:
        lines.append(
            f"[GOLD] {r['act']} × {r['ethnicity']} × {r['prompt_key']}"
            f"  avg={r['avg_score']:.1f}  seeds={r['seed1']},{r['seed2']}"
        )
        lines.append(
            f"  checkpoint: {r['checkpoint']}  cfg={r['cfg_scale']}  steps={r['steps']}  sampler={r['sampler']}"
        )
        lines.append(f"  pos: {r['positive_fragment'][:100]}")
        lines.append(f"  promoted: {r['promoted_at']}")
        if r["notes"]:
            lines.append(f"  notes: {r['notes']}")
        lines.append("")
    return "\n".join(lines)


@mcp.tool()
def get_failure_log(act: str = "", ethnicity: str = ""):
    """Return documented failures — retired candidates with reason and max score achieved.

    Args:
        act: Optional act filter.
        ethnicity: Optional ethnicity filter.
    """
    conn = _open_db()
    q = "SELECT * FROM failure_log"
    params: list = []
    filters = []
    if act:
        filters.append("act=?")
        params.append(act)
    if ethnicity:
        filters.append("ethnicity=?")
        params.append(ethnicity)
    if filters:
        q += " WHERE " + " AND ".join(filters)
    q += " ORDER BY documented_at DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    if not rows:
        return "No failures documented yet."
    lines = []
    for r in rows:
        lines.append(
            f"[RETIRED] {r['act']} × {r['ethnicity']} × {r['prompt_key']}"
            f"  attempts={r['attempts']}  max_score={r['max_score'] or 0:.1f}"
        )
        lines.append(f"  reason: {r['failure_reason']}")
    return "\n".join(lines)


@mcp.tool()
def add_mastery_candidate(
    act: str,
    ethnicity: str,
    prompt_key: str,
    positive_fragment: str,
    negative_fragment: str = "",
    seed1: int = 6000,
    seed2: int = 6001,
):
    """Add a new candidate to the mastery pool.

    Args:
        act: Act name (facial, creampie, doggy, missionary, blowjob, titjob, anal, cowgirl, dap)
        ethnicity: Ethnicity (latina, asian, black, white, indian, middle_eastern)
        prompt_key: Short label for this prompt variant (e.g. 'baseline', 'v2_closer', 'pov')
        positive_fragment: The act-specific positive prompt fragment (no quality/character/camera boilerplate)
        negative_fragment: Optional act-specific negative additions
        seed1: First seed (default 6000)
        seed2: Second seed (default 6001)
    """
    from mastery_loop import add_candidate

    conn = _open_db()
    cid = add_candidate(
        conn,
        act,
        ethnicity,
        prompt_key,
        positive_fragment,
        negative_fragment,
        seed1,
        seed2,
    )
    conn.close()
    return f"Candidate added: id={cid} {act}×{ethnicity}×{prompt_key} seeds={seed1},{seed2}"


@mcp.tool()
def seed_candidates_from_sweep():
    """Populate the mastery pool with baseline candidates from act_sweep.py prompts × all ethnicities.

    Generates one 'baseline' candidate per act×ethnicity using the proven act_sweep
    prompts as starting points. Run this once to bootstrap the pool.
    """
    from mastery_loop import seed_from_intelligence

    conn = _open_db()
    n = seed_from_intelligence(conn)
    conn.close()
    return f"Seeded {n} baseline candidates across all acts × ethnicities."


@mcp.tool()
def update_candidate_notes(candidate_id: int, notes: str):
    """Attach human notes to a candidate (observations, prompt ideas, issues).

    Args:
        candidate_id: The candidate id from get_next_batch output.
        notes: Free-text notes to attach.
    """
    from mastery_loop import _now

    conn = _open_db()
    conn.execute(
        "UPDATE candidates SET notes=?, updated_at=? WHERE id=?",
        (notes, _now(), candidate_id),
    )
    conn.commit()
    conn.close()
    return f"Notes updated for candidate {candidate_id}."


if __name__ == "__main__":
    mcp.run(transport="stdio")
