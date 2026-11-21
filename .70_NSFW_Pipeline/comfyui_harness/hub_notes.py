"""Scratch notes for the Matrix Seeding Hub. Keepers still promote to FINDINGS by hand."""
from __future__ import annotations

import sqlite3
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from db_paths import HUB_NOTES_DB
except ImportError:
    HUB_NOTES_DB = Path(__file__).resolve().parents[1] / "db" / "hub_notes.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS hub_notes (
    id TEXT PRIMARY KEY,
    scope TEXT NOT NULL,
    title TEXT NOT NULL DEFAULT '',
    body_md TEXT NOT NULL DEFAULT '',
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_hub_notes_scope ON hub_notes(scope);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@dataclass
class HubNote:
    id: str
    scope: str
    title: str = ""
    body_md: str = ""
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "scope": self.scope,
            "title": self.title,
            "body_md": self.body_md,
            "updated_at": self.updated_at,
        }


def open_db(path: Path | None = None) -> sqlite3.Connection:
    p = path or HUB_NOTES_DB
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def _row(row: sqlite3.Row) -> HubNote:
    return HubNote(
        id=row["id"],
        scope=row["scope"],
        title=row["title"] or "",
        body_md=row["body_md"] or "",
        updated_at=row["updated_at"] or "",
    )


def create_note(
    *,
    scope: str,
    title: str = "",
    body_md: str = "",
    db_path: Path | None = None,
) -> HubNote:
    if not scope.strip():
        raise ValueError("scope required")
    note = HubNote(
        id=f"note-{uuid.uuid4().hex[:10]}",
        scope=scope.strip(),
        title=title,
        body_md=body_md,
        updated_at=_utc_now(),
    )
    with open_db(db_path) as conn:
        conn.execute(
            "INSERT INTO hub_notes (id, scope, title, body_md, updated_at) VALUES (?,?,?,?,?)",
            (note.id, note.scope, note.title, note.body_md, note.updated_at),
        )
        conn.commit()
    return note


def update_note(
    note_id: str,
    *,
    title: str | None = None,
    body_md: str | None = None,
    scope: str | None = None,
    db_path: Path | None = None,
) -> HubNote:
    with open_db(db_path) as conn:
        row = conn.execute("SELECT * FROM hub_notes WHERE id=?", (note_id,)).fetchone()
        if row is None:
            raise KeyError(note_id)
        note = _row(row)
        if title is not None:
            note.title = title
        if body_md is not None:
            note.body_md = body_md
        if scope is not None:
            note.scope = scope.strip()
        note.updated_at = _utc_now()
        conn.execute(
            "UPDATE hub_notes SET scope=?, title=?, body_md=?, updated_at=? WHERE id=?",
            (note.scope, note.title, note.body_md, note.updated_at, note.id),
        )
        conn.commit()
    return note


def get_note(note_id: str, db_path: Path | None = None) -> HubNote | None:
    with open_db(db_path) as conn:
        row = conn.execute("SELECT * FROM hub_notes WHERE id=?", (note_id,)).fetchone()
    return _row(row) if row else None


def list_notes(
    *,
    scope: str | None = None,
    db_path: Path | None = None,
) -> list[HubNote]:
    with open_db(db_path) as conn:
        if scope:
            rows = conn.execute(
                "SELECT * FROM hub_notes WHERE scope=? ORDER BY updated_at DESC",
                (scope,),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM hub_notes ORDER BY updated_at DESC"
            ).fetchall()
    return [_row(r) for r in rows]


def delete_note(note_id: str, db_path: Path | None = None) -> bool:
    with open_db(db_path) as conn:
        cur = conn.execute("DELETE FROM hub_notes WHERE id=?", (note_id,))
        conn.commit()
        return cur.rowcount > 0
