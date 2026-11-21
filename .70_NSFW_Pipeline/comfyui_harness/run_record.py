"""Read Generation Run records; recover from PNG only when no row exists."""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any, Iterator

from comfyui_harness.db import MIGA_DB

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def _row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    try:
        meta = json.loads(row["metadata"] or "{}")
    except Exception:
        meta = {}
    loras: list = []
    try:
        loras = json.loads(row["lora_stack"] or "[]")
    except Exception:
        loras = []
    return {
        "id": row["id"],
        "run_name": row["run_name"],
        "status": row["status"],
        "seed": row["seed"],
        "cfg_scale": row["cfg_scale"],
        "steps": row["steps"],
        "sampler": row["sampler"],
        "positive_prompt": row["positive_prompt"] or "",
        "negative_prompt": row["negative_prompt"] or "",
        "session_name": row["session_name"],
        "comfyui_prompt_id": row["comfyui_prompt_id"],
        "output_path": row["output_path"],
        "started_at": row["started_at"],
        "completed_at": row["completed_at"],
        "lora_stack": loras,
        "checkpoint": meta.get("checkpoint"),
        "scheduler": meta.get("scheduler"),
        "prompt_parts": meta.get("prompt_parts"),
        "seed_role": meta.get("seed_role"),
        "metadata": meta,
        "source": "miga",
    }


def iter_runs(
    db_path: Path = MIGA_DB,
    *,
    exercise_id: str | None = None,
    newest_first: bool = False,
) -> Iterator[dict[str, Any]]:
    """Iterate authoritative Miga Generation Runs in a stable id order.

    Metadata is decoded once into the canonical Run Record shape. Exercise
    filtering is performed after decoding so this works with older SQLite
    builds without JSON functions and malformed metadata cannot hide rows.
    The cursor is streamed to keep memory bounded; callers may stop early.
    """
    if not db_path.is_file():
        return
    conn = _connect(db_path)
    direction = "DESC" if newest_first else "ASC"
    try:
        try:
            cursor = conn.execute(f"SELECT * FROM generation_runs ORDER BY id {direction}")
        except sqlite3.Error:
            return
        for row in cursor:
            record = _row_to_dict(row)
            if exercise_id is not None and record["metadata"].get("exercise_id") != exercise_id:
                continue
            yield record
    finally:
        conn.close()


def get_run(run_id: int, db_path: Path = MIGA_DB) -> dict[str, Any] | None:
    conn = _connect(db_path)
    row = conn.execute("SELECT * FROM generation_runs WHERE id=?", (run_id,)).fetchone()
    conn.close()
    return _row_to_dict(row) if row else None


def get_run_by_output(path: str | Path, db_path: Path = MIGA_DB) -> dict[str, Any] | None:
    """Match by exact output_path or by filename suffix (Comfy stores relative paths)."""
    p = Path(path)
    candidates = {p.as_posix(), str(p), p.name}
    conn = _connect(db_path)
    rows = conn.execute(
        "SELECT * FROM generation_runs WHERE output_path IS NOT NULL"
    ).fetchall()
    conn.close()
    for row in rows:
        op = row["output_path"] or ""
        if op in candidates or Path(op).name == p.name:
            return _row_to_dict(row)
    return None


def recover_from_png(path: str | Path) -> dict[str, Any]:
    """Single PNG recovery adapter (A1111 + Comfy). Used only when no miga row exists."""
    if str(_SCRIPTS) not in sys.path:
        sys.path.insert(0, str(_SCRIPTS))
    from png_metadata_normalize import extract

    norm, err = extract(Path(path))
    if err or not norm:
        raise ValueError(err or {"error": "no metadata"})
    return {
        "id": None,
        "run_name": Path(path).stem,
        "status": None,
        "seed": norm.get("seed"),
        "cfg_scale": norm.get("cfg"),
        "steps": norm.get("steps"),
        "sampler": norm.get("sampler"),
        "positive_prompt": norm.get("positive_prompt") or "",
        "negative_prompt": norm.get("negative_prompt") or "",
        "session_name": None,
        "comfyui_prompt_id": None,
        "output_path": Path(path).as_posix(),
        "lora_stack": [],
        "checkpoint": norm.get("checkpoint"),
        "scheduler": None,
        "prompt_parts": None,
        "seed_role": None,
        "metadata": {"recovery_format": norm.get("format")},
        "source": "png_recovery",
        "width": norm.get("width"),
        "height": norm.get("height"),
    }


def record_for_insight(path: str | Path, db_path: Path = MIGA_DB) -> dict[str, Any]:
    """Prefer the queue-time miga row; fall back to PNG recovery."""
    row = get_run_by_output(path, db_path=db_path)
    if row is not None:
        return row
    return recover_from_png(path)
