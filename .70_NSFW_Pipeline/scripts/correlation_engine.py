"""correlation_engine.py — Bayesian-confidence correlations from feature_scores."""

from __future__ import annotations

import json
import math
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PRIOR_WEIGHT = 10  # samples needed to reach 50% confidence


@dataclass
class ConfidenceLevel:
    label: str  # "low" | "medium" | "high" | "very_high"
    score: float

    @classmethod
    def from_score(cls, c: float) -> "ConfidenceLevel":
        if c >= 0.83:
            return cls("very_high", c)
        if c >= 0.67:
            return cls("high", c)
        if c >= 0.5:
            return cls("medium", c)
        return cls("low", c)


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _emit_event(event_type: str, payload: dict[str, Any]) -> None:
    """Append a structured event to intelligence_events.jsonl."""
    import os

    log_path = Path(__file__).resolve().parent / "intelligence_events.jsonl"
    entry = {"ts": _now(), "event": event_type, **payload}
    try:
        with open(log_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass


def ingest_run(
    db: Path,
    run_id: str,
    features: list[tuple[str, str]],
    score: float,
    act: str | None,
    source: str,
) -> int:
    """Insert feature→score observations for one run. Returns count inserted (0 if duplicate)."""
    conn = sqlite3.connect(str(db))
    conn.execute("PRAGMA journal_mode=WAL")
    existing = conn.execute(
        "SELECT id FROM ingest_log WHERE run_id=? AND source=?", (run_id, source)
    ).fetchone()
    if existing:
        conn.close()
        return 0

    inserted = 0
    ts = _now()
    for ftype, fval in features:
        conn.execute(
            "INSERT OR IGNORE INTO features (feature_type, feature_value) VALUES (?,?)",
            (ftype, fval),
        )
        fid = conn.execute(
            "SELECT id FROM features WHERE feature_type=? AND feature_value=?",
            (ftype, fval),
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO feature_scores (feature_id, run_id, score, act, source, scored_at)"
            " VALUES (?,?,?,?,?,?)",
            (fid, run_id, score, act, source, ts),
        )
        inserted += 1

    conn.execute(
        "INSERT OR IGNORE INTO ingest_log (run_id, source, ingested_at, features_extracted)"
        " VALUES (?,?,?,?)",
        (run_id, source, ts, inserted),
    )
    conn.commit()
    conn.close()

    if inserted > 0:
        _emit_event(
            "ingest",
            {
                "run_id": run_id,
                "source": source,
                "score": score,
                "act": act,
                "features": inserted,
            },
        )
    return inserted


def compute_correlations(db: Path) -> int:
    """Recompute correlations table from feature_scores. Returns rows updated."""
    conn = sqlite3.connect(str(db))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row

    # Population mean per act + global
    pop_means: dict[str | None, float] = {}
    for row in conn.execute(
        "SELECT act, AVG(score) as m FROM feature_scores GROUP BY act"
    ).fetchall():
        pop_means[row["act"]] = row["m"]
    global_mean = conn.execute("SELECT AVG(score) FROM feature_scores").fetchone()[0]
    pop_means[None] = global_mean or 5.0

    # Aggregate per feature×act with variance
    rows = conn.execute("""
        SELECT f.id AS fid,
               f.feature_type,
               f.feature_value,
               fs.act,
               COUNT(*)      AS n,
               AVG(fs.score) AS mean_val,
               SUM(fs.score * fs.score) AS sum_sq,
               SUM(fs.score)            AS sum_s
        FROM   feature_scores fs
        JOIN   features f ON f.id = fs.feature_id
        GROUP  BY f.id, fs.act
    """).fetchall()

    updated = 0
    ts = _now()
    new_findings: list[str] = []

    for r in rows:
        n = r["n"]
        mean = r["mean_val"]
        # population std dev: sqrt(E[x²] - E[x]²)
        std = math.sqrt(max(0.0, r["sum_sq"] / n - mean * mean)) if n > 0 else 0.0
        confidence = n / (n + PRIOR_WEIGHT)
        pop = pop_means.get(r["act"]) or pop_means[None]
        lift = mean - pop
        level = ConfidenceLevel.from_score(confidence)
        finding = (
            f"{r['feature_type']}={r['feature_value']} "
            f"→ mean {mean:.1f} (lift {lift:+.1f}, n={n}, conf={level.label})"
        )

        # Check if this is a new significant finding
        existing = conn.execute(
            "SELECT confidence FROM correlations WHERE feature_id=? AND (act=? OR (act IS NULL AND ? IS NULL))",
            (r["fid"], r["act"], r["act"]),
        ).fetchone()
        is_new = existing is None or (
            existing["confidence"] < 0.5 and confidence >= 0.5
        )

        # NULL-safe upsert: SQLite ON CONFLICT doesn't match NULL=NULL
        conn.execute(
            "DELETE FROM correlations WHERE feature_id=? AND act IS ?",
            (r["fid"], r["act"]),
        )
        conn.execute(
            """INSERT INTO correlations
                   (feature_id, act, sample_count, mean_score, std_dev,
                    population_mean, lift, confidence, last_updated, finding)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (r["fid"], r["act"], n, mean, std, pop, lift, confidence, ts, finding),
        )
        updated += 1
        if is_new and abs(lift) >= 0.3 and confidence >= 0.5:
            new_findings.append(finding)

    conn.commit()
    conn.close()

    _emit_event(
        "correlate", {"rows_updated": updated, "new_findings": len(new_findings)}
    )
    for f in new_findings:
        _emit_event("finding_emerged", {"finding": f})

    return updated


def get_findings(
    db: Path,
    min_confidence: float = 0.5,
    min_abs_lift: float = 0.3,
    act: str | None = None,
    limit: int = 20,
) -> list[dict[str, Any]]:
    """Return top findings sorted by |lift| × confidence."""
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    q = """
        SELECT c.*, f.feature_type, f.feature_value
        FROM   correlations c
        JOIN   features f ON f.id = c.feature_id
        WHERE  c.confidence >= ? AND ABS(c.lift) >= ?
    """
    params: list[Any] = [min_confidence, min_abs_lift]
    if act is not None:
        q += " AND c.act = ?"
        params.append(act)
    q += " ORDER BY ABS(c.lift) * c.confidence DESC LIMIT ?"
    params.append(limit)
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]
