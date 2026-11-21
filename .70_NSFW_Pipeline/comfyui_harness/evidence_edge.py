"""Evidence edges proposed from Prompt Exercises; promotion is manual."""
from __future__ import annotations

import json
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from comfyui_harness.prompt_exercise import open_db

EDGE_STATUSES = frozenset({"proposed", "accepted", "rejected", "needs_more_n"})
DIRECTIONS = frozenset({"improves", "hurts", "flat", "mixed"})


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class EvidenceEdge:
    id: str
    exercise_id: str
    from_node: str
    to_node: str
    direction: str
    delta: float | None = None
    n: int = 0
    sources: list[str] | None = None
    status: str = "proposed"
    notes: str = ""
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self) -> None:
        if self.sources is None:
            self.sources = []

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "exercise_id": self.exercise_id,
            "from_node": self.from_node,
            "to_node": self.to_node,
            "direction": self.direction,
            "delta": self.delta,
            "n": self.n,
            "sources": list(self.sources or []),
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


def propose_edge(
    *,
    exercise_id: str,
    from_node: str,
    to_node: str,
    direction: str,
    delta: float | None = None,
    n: int = 0,
    sources: list[str] | None = None,
    notes: str = "",
    db_path: Path | None = None,
) -> EvidenceEdge:
    if direction not in DIRECTIONS:
        raise ValueError(f"invalid direction: {direction!r}")
    now = _utc_now()
    edge = EvidenceEdge(
        id=f"edge-{uuid.uuid4().hex[:10]}",
        exercise_id=exercise_id,
        from_node=from_node,
        to_node=to_node,
        direction=direction,
        delta=delta,
        n=n,
        sources=list(sources or []),
        status="proposed",
        notes=notes,
        created_at=now,
        updated_at=now,
    )
    conn = open_db(db_path)
    # ensure exercise exists
    row = conn.execute(
        "SELECT id FROM prompt_exercises WHERE id=?", (exercise_id,)
    ).fetchone()
    if not row:
        conn.close()
        raise KeyError(f"unknown exercise_id: {exercise_id}")
    conn.execute(
        """INSERT INTO evidence_edges
           (id, exercise_id, from_node, to_node, direction, delta, n, sources_json,
            status, notes, created_at, updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            edge.id,
            edge.exercise_id,
            edge.from_node,
            edge.to_node,
            edge.direction,
            edge.delta,
            edge.n,
            json.dumps(edge.sources),
            edge.status,
            edge.notes,
            edge.created_at,
            edge.updated_at,
        ),
    )
    conn.commit()
    conn.close()
    return edge


def set_edge_status(
    edge_id: str,
    status: str,
    db_path: Path | None = None,
    notes: str | None = None,
) -> EvidenceEdge:
    if status not in EDGE_STATUSES:
        raise ValueError(f"invalid edge status: {status!r}")
    conn = open_db(db_path)
    row = conn.execute("SELECT * FROM evidence_edges WHERE id=?", (edge_id,)).fetchone()
    if not row:
        conn.close()
        raise KeyError(edge_id)
    now = _utc_now()
    if notes is None:
        conn.execute(
            "UPDATE evidence_edges SET status=?, updated_at=? WHERE id=?",
            (status, now, edge_id),
        )
    else:
        conn.execute(
            "UPDATE evidence_edges SET status=?, notes=?, updated_at=? WHERE id=?",
            (status, notes, now, edge_id),
        )
    conn.commit()
    row = conn.execute("SELECT * FROM evidence_edges WHERE id=?", (edge_id,)).fetchone()
    conn.close()
    return _row_to_edge(row)


def accept_edge(edge_id: str, db_path: Path | None = None) -> EvidenceEdge:
    return set_edge_status(edge_id, "accepted", db_path=db_path)


def reject_edge(edge_id: str, db_path: Path | None = None, notes: str = "") -> EvidenceEdge:
    return set_edge_status(edge_id, "rejected", db_path=db_path, notes=notes)


def needs_more_n(edge_id: str, db_path: Path | None = None) -> EvidenceEdge:
    return set_edge_status(edge_id, "needs_more_n", db_path=db_path)


def list_edges(
    exercise_id: str | None = None,
    *,
    status: str | None = None,
    db_path: Path | None = None,
) -> list[EvidenceEdge]:
    conn = open_db(db_path)
    q = "SELECT * FROM evidence_edges WHERE 1=1"
    params: list[Any] = []
    if exercise_id:
        q += " AND exercise_id=?"
        params.append(exercise_id)
    if status:
        q += " AND status=?"
        params.append(status)
    q += " ORDER BY created_at DESC"
    rows = conn.execute(q, params).fetchall()
    conn.close()
    return [_row_to_edge(r) for r in rows]


def _row_to_edge(row: sqlite3.Row) -> EvidenceEdge:
    return EvidenceEdge(
        id=row["id"],
        exercise_id=row["exercise_id"],
        from_node=row["from_node"],
        to_node=row["to_node"],
        direction=row["direction"],
        delta=row["delta"],
        n=int(row["n"] or 0),
        sources=json.loads(row["sources_json"] or "[]"),
        status=row["status"],
        notes=row["notes"] or "",
        created_at=row["created_at"] or "",
        updated_at=row["updated_at"] or "",
    )
