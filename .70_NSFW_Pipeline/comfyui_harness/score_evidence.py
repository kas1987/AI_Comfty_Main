"""Normalized score evidence for a Generation Run.

Future adapters (not wired here): PickScore, ImageReward, Image Browser stars.
Mastery attempts and review-hub sqlite stay on their own tables for now.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from datetime import datetime, timezone
import math
from pathlib import Path
from typing import Any

from comfyui_harness.db import MIGA_DB
from comfyui_harness.run_record import get_run

TARGET_FIT_RUBRIC = "atlas-target-fit/v1"
TARGET_FIT_REQUIRED = frozenset(
    {"aurora_quadrant_fit", "soft_size_fit", "checkpoint_prompt_fit", "technical_quality"}
)

ALLOWED_SOURCES = frozenset(
    {
        "lmstudio",
        "ollama",
        "metadata",
        "human",
        "vlm",
        "pickscore",
        "imagereward",
    }
)

# Live miga.db CHECK(scorer IN ('ollama','user')); map richer sources into that column.
_SCORER_COLUMN = {
    "human": "user",
}

RUN_SCORES_DDL = """
CREATE TABLE IF NOT EXISTS run_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES generation_runs(id),
    scorer TEXT NOT NULL,
    model_used TEXT,
    letter_grade TEXT NOT NULL,
    numeric_score REAL NOT NULL,
    dimensions TEXT,
    artifacts TEXT,
    notes TEXT,
    scored_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
)
"""


@dataclass
class Evidence:
    run_id: int
    source: str
    traits: dict[str, float] = field(default_factory=dict)
    overall: float | None = None
    notes: str = ""
    raw: dict[str, Any] = field(default_factory=dict)


def letter_grade(overall: float) -> str:
    if overall >= 9:
        return "S+"
    if overall >= 8:
        return "S"
    if overall >= 7:
        return "B+"
    if overall >= 6:
        return "B"
    return "F"


def from_score_result(run_id: int, result: Any) -> Evidence:
    """Adapter from scripts.scorer.ScoreResult."""
    return Evidence(
        run_id=run_id,
        source=str(result.scorer_type),
        traits=dict(result.dimensions or {}),
        overall=float(result.score_value),
        notes=str(result.rationale or ""),
        raw={
            "model_used": getattr(result, "model_used", "") or "",
            "confidence": getattr(result, "confidence", ""),
        },
    )


def from_human(
    run_id: int,
    overall: float,
    traits: dict[str, float] | None = None,
    notes: str = "",
    provenance: dict[str, Any] | None = None,
) -> Evidence:
    return Evidence(
        run_id=run_id,
        source="human",
        traits=dict(traits or {}),
        overall=float(overall),
        notes=notes,
        raw=dict(provenance or {}),
    )


def review_record_provenance(record: dict[str, Any], *, source_ref: str) -> dict[str, Any]:
    """Preserve scorer attribution when importing a reviewed SCORES.json record."""
    provenance = {
        key: record[key]
        for key in ("reviewer", "source", "reviewed_at", "rubric", "rubric_version")
        if record.get(key) not in (None, "")
    }
    if source_ref:
        provenance["score_record"] = str(source_ref).replace("\\", "/")
    return provenance


def record_evidence(db_path: Path, evidence: Evidence) -> int:
    """Write Evidence into miga.db run_scores. Returns run_scores.id."""
    if evidence.source not in ALLOWED_SOURCES:
        raise ValueError(f"unknown evidence source: {evidence.source!r}")
    if evidence.overall is None:
        raise ValueError("evidence.overall is required")

    scorer = _SCORER_COLUMN.get(evidence.source, "ollama")
    dims = {"_source": evidence.source, **evidence.traits}
    model_used = str(evidence.raw.get("model_used") or "")
    grade = letter_grade(evidence.overall)
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    artifacts = json.dumps(evidence.raw, sort_keys=True) if evidence.raw else None

    conn = sqlite3.connect(str(db_path))
    conn.execute(RUN_SCORES_DDL)
    cur = conn.execute(
        """INSERT INTO run_scores
           (run_id, scorer, model_used, letter_grade, numeric_score, dimensions, artifacts, notes, scored_at)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        (
            evidence.run_id,
            scorer,
            model_used,
            grade,
            evidence.overall,
            json.dumps(dims),
            artifacts,
            evidence.notes,
            ts,
        ),
    )
    conn.commit()
    row_id = cur.lastrowid
    conn.close()
    assert row_id is not None
    return int(row_id)


def record_atlas_target_fit(
    db_path: Path,
    run_id: int,
    scores: dict[str, Any],
    *,
    notes: str = "",
) -> int:
    """Record a human image assessment against the run's pinned subject snapshot."""
    run = get_run(run_id, db_path=db_path)
    if run is None:
        raise KeyError(f"unknown Generation Run: {run_id}")
    if not isinstance(notes, str):
        raise ValueError("notes must be text")
    if run.get("status") != "completed" or not run.get("output_path"):
        raise ValueError("target-fit evidence requires a completed run with an output")
    metadata = run.get("metadata") or {}
    context = metadata.get("atlas_context") or {}
    if not context.get("snapshot_sha256"):
        raise ValueError("run has no pinned Atlas/Aurora/Checkpoint context")
    if not isinstance(scores, dict) or not TARGET_FIT_REQUIRED.issubset(scores):
        raise ValueError("all required target-fit criteria must be scored")

    traits: dict[str, float] = {}
    for name, value in scores.items():
        if name not in TARGET_FIT_REQUIRED and name != "hang_fit":
            raise ValueError(f"unknown target-fit criterion: {name!r}")
        if isinstance(value, bool):
            raise ValueError(f"{name} must be a number from 0 to 10")
        try:
            score = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{name} must be a number from 0 to 10") from exc
        if not math.isfinite(score) or not 0 <= score <= 10:
            raise ValueError(f"{name} must be a number from 0 to 10")
        traits[name] = score
    hang_target = (context.get("aurora", {}).get("metrics") or {}).get("hang")
    if "hang_fit" in traits and hang_target in (None, "", "unknown"):
        raise ValueError("hang_fit requires a recorded Aurora hang target")
    if len(notes) > 4000:
        raise ValueError("notes must be 4000 characters or fewer")

    overall = sum(traits.values()) / len(traits)
    target = context.get("aurora", {}).get("metrics") or {}
    evidence = Evidence(
        run_id=run_id,
        source="human",
        traits=traits,
        overall=overall,
        notes=notes.strip(),
        raw={
            "evaluation_kind": "atlas_target_fit",
            "rubric_version": TARGET_FIT_RUBRIC,
            "context_snapshot": context["snapshot_sha256"],
            "atlas_slug": metadata.get("atlas_slug"),
            "target_aurora": {
                key: target.get(key)
                for key in ("quadrant", "soft_size", "hang", "natural_hang_affinity")
                if target.get(key) is not None
            },
            "output_path": run["output_path"],
        },
    )
    return record_evidence(db_path, evidence)


def list_evidence(db_path: Path, run_id: int) -> list[dict[str, Any]]:
    """Return Score Evidence for one run, newest first, with provenance decoded."""
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT * FROM run_scores WHERE run_id=? ORDER BY id DESC", (run_id,)
        ).fetchall()
    except sqlite3.OperationalError:
        return []
    finally:
        conn.close()

    output = []
    for row in rows:
        try:
            dimensions = json.loads(row["dimensions"] or "{}")
        except (TypeError, json.JSONDecodeError):
            dimensions = {}
        try:
            artifacts = json.loads(row["artifacts"] or "{}") if "artifacts" in row.keys() else {}
        except (TypeError, json.JSONDecodeError):
            artifacts = {}
        output.append(
            {
                "id": row["id"],
                "scorer": row["scorer"],
                "source": dimensions.pop("_source", row["scorer"]),
                "letter_grade": row["letter_grade"],
                "numeric_score": row["numeric_score"],
                "dimensions": dimensions,
                "artifacts": artifacts,
                "notes": row["notes"] or "",
                "scored_at": row["scored_at"],
            }
        )
    return output


def record_evidence_for_image(
    miga_db: Path,
    img_path: Path,
    result: Any,
) -> int | None:
    """Resolve run by output filename, then record ScoreResult evidence."""
    conn = sqlite3.connect(str(miga_db))
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT id FROM generation_runs WHERE output_path LIKE ? AND status='completed'",
        (f"%{img_path.name}%",),
    ).fetchone()
    conn.close()
    if not row:
        return None
    return record_evidence(miga_db, from_score_result(int(row["id"]), result))
