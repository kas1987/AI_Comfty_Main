"""Keep Seed Library + Run Index current from miga (authoritative).

PNG metadata is recovery only — it does not carry matrix_id / seed_categories.
Always queue through GenerationRuns so miga has the row; then call index_run
or sync_all.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

try:
    from db_paths import MIGA_DB, RUN_INDEX_DB, SEED_LIBRARY_DB
except ImportError:
    _PIPE = Path(__file__).resolve().parents[1]
    _HUB = _PIPE.parent
    MIGA_DB = _PIPE / "db" / "miga.db"
    SEED_LIBRARY_DB = _HUB / ".80_DBs" / "seed_library.db"
    RUN_INDEX_DB = _HUB / ".80_DBs" / "run_index.db"

from comfyui_harness.run_index import (
    init_db as init_run_index,
    link_grade,
    upsert_run,
)
from comfyui_harness.run_index import connect as connect_run_index
from comfyui_harness.seed_library import (
    categories_for_meta,
    init_db as init_seed_library,
    record_use,
    refresh_seed_stats,
    tag_seed,
)
from comfyui_harness.seed_library import connect as connect_seed_library


def _load_run(miga_run_id: int, miga_path: Path | None = None) -> dict[str, Any] | None:
    path = Path(miga_path) if miga_path else MIGA_DB
    if not path.is_file():
        return None
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            """SELECT id, seed, session_name, run_name, output_path, status,
                      started_at, metadata
               FROM generation_runs WHERE id=?""",
            (int(miga_run_id),),
        ).fetchone()
        if not row:
            return None
        meta: dict[str, Any] = {}
        try:
            meta = json.loads(row["metadata"] or "{}")
        except json.JSONDecodeError:
            meta = {}
        return {**dict(row), "metadata": meta}
    finally:
        conn.close()


def index_run(miga_run_id: int, *, miga_path: Path | None = None) -> dict[str, Any]:
    """Incremental upsert of one Generation Run into Seed Library + Run Index."""
    row = _load_run(miga_run_id, miga_path=miga_path)
    if not row:
        return {"ok": False, "error": f"miga_run_id {miga_run_id} not found"}
    meta = row["metadata"] or {}
    seed = int(row["seed"] or 0)
    session = row["session_name"] or ""
    matrix_id = meta.get("matrix_id") if isinstance(meta.get("matrix_id"), str) else None
    checkpoint = meta.get("checkpoint") if isinstance(meta.get("checkpoint"), str) else None
    cats = categories_for_meta(meta, matrix_id=matrix_id, session_name=session)
    primary = cats[0] if cats else None

    init_seed_library(SEED_LIBRARY_DB)
    sconn = connect_seed_library(SEED_LIBRARY_DB)
    try:
        record_use(
            sconn,
            seed=seed,
            miga_run_id=int(row["id"]),
            category_id=primary,
            matrix_id=matrix_id,
            session_name=session or None,
            checkpoint=checkpoint,
            used_at=row["started_at"],
        )
        for cat in cats:
            tag_seed(
                sconn,
                seed,
                cat,
                source="inferred",
                matrix_id=matrix_id or "",
                note="index_run",
            )
        refresh_seed_stats(sconn, seed)
        sconn.commit()
    finally:
        sconn.close()

    init_run_index(RUN_INDEX_DB)
    rconn = connect_run_index(RUN_INDEX_DB)
    try:
        upsert_run(
            rconn,
            miga_run_id=int(row["id"]),
            seed=seed,
            checkpoint=checkpoint,
            matrix_id=matrix_id,
            session_name=session or None,
            run_name=row["run_name"],
            output_path=row["output_path"],
            status=row["status"],
            started_at=row["started_at"],
            seed_categories=cats,
        )
        # Pull any miga scores for this run
        mpath = Path(miga_path) if miga_path else MIGA_DB
        if mpath.is_file():
            mconn = sqlite3.connect(str(mpath))
            mconn.row_factory = sqlite3.Row
            try:
                scores = mconn.execute(
                    """SELECT id, letter_grade, numeric_score, notes
                       FROM run_scores WHERE run_id=?""",
                    (int(row["id"]),),
                ).fetchall()
            finally:
                mconn.close()
            for sc in scores:
                link_grade(
                    rconn,
                    miga_run_id=int(row["id"]),
                    source="miga_score",
                    ref=str(sc["id"]),
                    letter_grade=sc["letter_grade"],
                    numeric_score=sc["numeric_score"],
                    note=(sc["notes"] or "")[:200],
                )
        rconn.commit()
    finally:
        rconn.close()

    return {
        "ok": True,
        "miga_run_id": int(row["id"]),
        "seed": seed,
        "categories": cats,
        "matrix_id": matrix_id,
        "checkpoint": checkpoint,
    }


def sync_all(*, miga_path: Path | None = None) -> dict[str, Any]:
    """Full rebuild from miga (repair / end-of-sweep)."""
    from comfyui_harness.run_index import sync_from_miga as sync_run_index
    from comfyui_harness.seed_library import sync_from_miga as sync_seed_library

    init_seed_library(SEED_LIBRARY_DB)
    init_run_index(RUN_INDEX_DB)
    out: dict[str, Any] = {}
    sconn = connect_seed_library(SEED_LIBRARY_DB)
    try:
        out["seed_library"] = sync_seed_library(sconn, miga_path=miga_path)
    finally:
        sconn.close()
    rconn = connect_run_index(RUN_INDEX_DB)
    try:
        out["run_index"] = sync_run_index(rconn, miga_path=miga_path)
    finally:
        rconn.close()
    return out


def index_run_safe(miga_run_id: int) -> None:
    """Best-effort index; never fail the Generation Run path."""
    import os

    if os.environ.get("PYTEST_CURRENT_TEST"):
        return
    try:
        index_run(miga_run_id)
    except Exception:
        pass
