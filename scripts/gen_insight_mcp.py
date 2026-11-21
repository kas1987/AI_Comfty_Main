"""
gen_insight_mcp.py — MCP server exposing generation intelligence findings.

Register in claude_desktop_config.json:
{
  "mcpServers": {
    "gen-insight": {
      "command": "python",
      "args": ["D:\\.000_AI\\scripts\\gen_insight_mcp.py"]
    }
  }
}
"""

from __future__ import annotations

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

CONFIG_PATH = Path(__file__).resolve().parent / "pipeline_config.yaml"


def _cfg() -> dict:
    with open(CONFIG_PATH) as f:
        return yaml.safe_load(f)


def _db_path() -> Path:
    return Path(_cfg()["intelligence_db"])


mcp = FastMCP("gen-insight")


@mcp.tool()
def get_findings(act: str = "", min_confidence: float = 0.5, limit: int = 20):
    """Return confidence-weighted findings for what parameters produce high scores.

    Args:
        act: Filter to a specific act (dap, anal, doggy, missionary, cowgirl,
             blowjob, titjob, creampie, facial) or empty string for global.
        min_confidence: Minimum confidence threshold 0-1. Default 0.5 (medium).
        limit: Maximum findings to return.
    """
    from correlation_engine import ConfidenceLevel, get_findings as _get
    from gen_intelligence_db import init_db

    db = init_db(_db_path())
    findings = _get(db, min_confidence=min_confidence, act=act or None, limit=limit)
    if not findings:
        return "No findings yet — run: python insight_daemon.py ingest && correlate"
    lines = []
    for f in findings:
        conf = ConfidenceLevel.from_score(f["confidence"])
        sign = "+" if f["lift"] > 0 else ""
        lines.append(
            f"[{conf.label}] {f['feature_type']}={f['feature_value']} "
            f"act={f['act'] or 'global'} mean={f['mean_score']:.1f} "
            f"lift={sign}{f['lift']:.2f} n={f['sample_count']}"
        )
    return "\n".join(lines)


@mcp.tool()
def get_lora_insights(lora_name: str, act: str = ""):
    """Return score correlation data for a specific LoRA across all acts.

    Args:
        lora_name: Partial or full LoRA filename (e.g. 'TigOlBitties').
        act: Optional act filter.
    """
    from gen_intelligence_db import init_db

    db = init_db(_db_path())
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    q = (
        "SELECT c.*, f.feature_value FROM correlations c "
        "JOIN features f ON f.id = c.feature_id "
        "WHERE f.feature_type IN ('lora','lora_weight') AND f.feature_value LIKE ?"
    )
    params = [f"%{lora_name}%"]
    if act:
        q += " AND c.act = ?"
        params.append(act)
    q += " ORDER BY c.mean_score * c.confidence DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    if not rows:
        return (
            f"No data for LoRA matching '{lora_name}' — run ingest + correlate first."
        )
    lines = []
    for r in rows:
        lines.append(
            f"{r['feature_value']} | act={r['act'] or 'global'} | "
            f"mean={r['mean_score']:.1f} lift={r['lift']:+.2f} "
            f"n={r['sample_count']} conf={r['confidence']:.2f}"
        )
    return "\n".join(lines)


@mcp.tool()
def get_checkpoint_ranking(act: str = ""):
    """Return checkpoints ranked by confidence-weighted mean score.

    Args:
        act: Optional act filter (e.g. 'dap', 'facial').
    """
    from gen_intelligence_db import init_db

    db = init_db(_db_path())
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    q = (
        "SELECT c.*, f.feature_value FROM correlations c "
        "JOIN features f ON f.id = c.feature_id "
        "WHERE f.feature_type = 'checkpoint'"
    )
    params: list = []
    if act:
        q += " AND c.act = ?"
        params.append(act)
    q += " ORDER BY c.mean_score * c.confidence DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    if not rows:
        return "No checkpoint data yet — run ingest + correlate first."
    lines = []
    for i, r in enumerate(rows, 1):
        lines.append(
            f"{i}. {r['feature_value']} | act={r['act'] or 'global'} | "
            f"mean={r['mean_score']:.1f} lift={r['lift']:+.2f} "
            f"n={r['sample_count']} conf={r['confidence']:.2f}"
        )
    return "\n".join(lines)


@mcp.tool()
def add_user_feedback(
    feature_type: str,
    feature_value: str,
    feedback_type: str,
    act: str = "",
    note: str = "",
):
    """Record user feedback on a correlation finding to shape future confidence weighting.

    Args:
        feature_type: e.g. 'lora', 'checkpoint', 'tag', 'cfg_bucket'
        feature_value: e.g. 'TigOlBitties_PONY.safetensors'
        feedback_type: 'confirm' | 'reject' | 'note'
        act: Optional act scope (e.g. 'dap')
        note: Free-text note
    """
    from datetime import datetime, timezone

    from gen_intelligence_db import init_db

    db = init_db(_db_path())
    conn = sqlite3.connect(str(db))
    fid_row = conn.execute(
        "SELECT id FROM features WHERE feature_type=? AND feature_value=?",
        (feature_type, feature_value),
    ).fetchone()
    if not fid_row:
        conn.close()
        return f"Feature not found: {feature_type}={feature_value}. Run ingest first."
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    conn.execute(
        "INSERT INTO user_feedback (feature_id, act, feedback_type, note, created_at)"
        " VALUES (?,?,?,?,?)",
        (fid_row[0], act or None, feedback_type, note, ts),
    )
    conn.commit()
    conn.close()
    return f"Feedback recorded: {feedback_type} on {feature_type}={feature_value}"


@mcp.tool()
def get_recent_events(limit: int = 20):
    """Return the most recent intelligence events (ingest, correlate, finding_emerged).

    Args:
        limit: Number of events to return (most recent first).
    """
    import json

    log_path = Path(__file__).resolve().parent / "intelligence_events.jsonl"
    if not log_path.exists():
        return "No events yet — run insight_daemon.py ingest first."
    lines = log_path.read_text(encoding="utf-8").strip().splitlines()
    recent = lines[-limit:] if len(lines) > limit else lines
    out = []
    for line in reversed(recent):
        try:
            e = json.loads(line)
            out.append(
                f"[{e.get('ts', '')}] {e.get('event', '')} {json.dumps({k: v for k, v in e.items() if k not in ('ts', 'event')})}"
            )
        except Exception:
            out.append(line)
    return "\n".join(out) if out else "No events."


@mcp.tool()
def get_reseed_candidates(
    act: str = "",
    min_score: float = 8.0,
    limit: int = 20,
):
    """Return high-scoring runs with full generation params for re-seeding.

    Args:
        act: Filter to a specific act (dap, anal, doggy, etc.) or empty for all.
        min_score: Minimum score threshold (default 8.0 = S tier).
        limit: Max results to return.
    """
    import json

    from gen_intelligence_db import init_db

    db = init_db(_db_path())
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    q = """
        SELECT run_id, act, score, seed, checkpoint, lora_stack_json,
               cfg_scale, steps, sampler, scheduler, width, height,
               positive_prompt, img_path, folder
        FROM run_metadata
        WHERE score >= ?
    """
    params: list = [min_score]
    if act:
        q += " AND act = ?"
        params.append(act)
    q += " ORDER BY score DESC, seed LIMIT ?"
    params.append(limit)
    rows = conn.execute(q, params).fetchall()
    conn.close()
    if not rows:
        return f"No runs found with score >= {min_score} — run sample-folder first."
    lines = []
    for r in rows:
        loras = json.loads(r["lora_stack_json"] or "[]")
        lora_str = (
            ", ".join(f"{l['name']}@{l.get('weight_model', 1.0)}" for l in loras)
            if loras
            else "none"
        )
        lines.append(
            f"score={r['score']} act={r['act'] or 'global'} seed={r['seed']} "
            f"ckpt={r['checkpoint']} cfg={r['cfg_scale']} steps={r['steps']} "
            f"sampler={r['sampler']} {r['width']}x{r['height']}\n"
            f"  loras: {lora_str}\n"
            f"  file: {r['img_path']}"
        )
    return "\n\n".join(lines)


if __name__ == "__main__":
    mcp.run(transport="stdio")
