"""Run Index: thin join layer keyed on miga_run_id.

Keeps Seed Library clean. Links Generation Runs to optional grade pointers
(miga scores, GRADES.md paths, manual packs) without owning grade prose.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from db_paths import MIGA_DB, RUN_INDEX_DB
except ImportError:
    _HUB = Path(__file__).resolve().parents[2]
    RUN_INDEX_DB = _HUB / ".80_DBs" / "run_index.db"
    MIGA_DB = Path(__file__).resolve().parents[1] / "db" / "miga.db"

GRADE_SOURCES = frozenset({"miga_score", "grades_md", "manual_pack", "hub_note", "other"})

SCHEMA = """
CREATE TABLE IF NOT EXISTS run_index (
    miga_run_id INTEGER PRIMARY KEY,
    seed INTEGER NOT NULL,
    checkpoint TEXT,
    matrix_id TEXT,
    session_name TEXT,
    run_name TEXT,
    output_path TEXT,
    status TEXT,
    started_at TEXT,
    seed_categories_json TEXT NOT NULL DEFAULT '[]',
    indexed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS grade_links (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    miga_run_id INTEGER NOT NULL REFERENCES run_index(miga_run_id),
    source TEXT NOT NULL
        CHECK(source IN ('miga_score','grades_md','manual_pack','hub_note','other')),
    ref TEXT NOT NULL,
    letter_grade TEXT,
    numeric_score REAL,
    note TEXT NOT NULL DEFAULT '',
    linked_at TEXT NOT NULL,
    UNIQUE(miga_run_id, source, ref)
);

CREATE INDEX IF NOT EXISTS idx_run_index_seed ON run_index(seed);
CREATE INDEX IF NOT EXISTS idx_run_index_ckpt ON run_index(checkpoint);
CREATE INDEX IF NOT EXISTS idx_run_index_matrix ON run_index(matrix_id);
CREATE INDEX IF NOT EXISTS idx_grade_links_run ON grade_links(miga_run_id);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: Path | None = None) -> sqlite3.Connection:
    db = Path(path) if path else RUN_INDEX_DB
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(path: Path | None = None) -> Path:
    db = Path(path) if path else RUN_INDEX_DB
    conn = connect(db)
    try:
        conn.executescript(SCHEMA)
        conn.commit()
    finally:
        conn.close()
    return db


def _categories_from_meta(meta: dict[str, Any]) -> list[str]:
    out: list[str] = []
    raw = meta.get("seed_categories")
    if isinstance(raw, list):
        for c in raw:
            if isinstance(c, str) and c and c not in out:
                out.append(c)
    one = meta.get("seed_category")
    if isinstance(one, str) and one and one not in out:
        out.append(one)
    return out


def upsert_run(
    conn: sqlite3.Connection,
    *,
    miga_run_id: int,
    seed: int,
    checkpoint: str | None = None,
    matrix_id: str | None = None,
    session_name: str | None = None,
    run_name: str | None = None,
    output_path: str | None = None,
    status: str | None = None,
    started_at: str | None = None,
    seed_categories: list[str] | None = None,
) -> None:
    now = _utc_now()
    cats = json.dumps(list(seed_categories or []))
    conn.execute(
        """INSERT INTO run_index(
             miga_run_id, seed, checkpoint, matrix_id, session_name, run_name,
             output_path, status, started_at, seed_categories_json, indexed_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)
           ON CONFLICT(miga_run_id) DO UPDATE SET
             seed=excluded.seed,
             checkpoint=excluded.checkpoint,
             matrix_id=excluded.matrix_id,
             session_name=excluded.session_name,
             run_name=excluded.run_name,
             output_path=excluded.output_path,
             status=excluded.status,
             started_at=excluded.started_at,
             seed_categories_json=excluded.seed_categories_json,
             indexed_at=excluded.indexed_at""",
        (
            int(miga_run_id),
            int(seed),
            checkpoint,
            matrix_id,
            session_name,
            run_name,
            output_path,
            status,
            started_at,
            cats,
            now,
        ),
    )


def link_grade(
    conn: sqlite3.Connection,
    *,
    miga_run_id: int,
    source: str,
    ref: str,
    letter_grade: str | None = None,
    numeric_score: float | None = None,
    note: str = "",
) -> None:
    if source not in GRADE_SOURCES:
        raise ValueError(f"Unknown grade source: {source!r}; allowed {sorted(GRADE_SOURCES)}")
    if not ref:
        raise ValueError("ref is required")
    exists = conn.execute(
        "SELECT 1 FROM run_index WHERE miga_run_id=?", (int(miga_run_id),)
    ).fetchone()
    if not exists:
        raise KeyError(f"miga_run_id {miga_run_id} not in run_index — sync first")
    conn.execute(
        """INSERT INTO grade_links(miga_run_id, source, ref, letter_grade, numeric_score, note, linked_at)
           VALUES(?,?,?,?,?,?,?)
           ON CONFLICT(miga_run_id, source, ref) DO UPDATE SET
             letter_grade=excluded.letter_grade,
             numeric_score=excluded.numeric_score,
             note=CASE WHEN excluded.note!='' THEN excluded.note ELSE grade_links.note END,
             linked_at=excluded.linked_at""",
        (
            int(miga_run_id),
            source,
            str(ref),
            letter_grade,
            numeric_score,
            note or "",
            _utc_now(),
        ),
    )


def sync_from_miga(
    conn: sqlite3.Connection,
    *,
    miga_path: Path | None = None,
) -> dict[str, int]:
    """Rebuild run_index from miga; auto-link run_scores as miga_score."""
    miga = Path(miga_path) if miga_path else MIGA_DB
    if not miga.is_file():
        raise FileNotFoundError(f"miga.db not found: {miga}")
    stats = {"runs_upserted": 0, "scores_linked": 0}
    mconn = sqlite3.connect(str(miga))
    mconn.row_factory = sqlite3.Row
    try:
        runs = mconn.execute(
            """SELECT id, seed, session_name, run_name, output_path, status,
                      started_at, metadata
               FROM generation_runs ORDER BY id"""
        ).fetchall()
        scores = mconn.execute(
            """SELECT id, run_id, scorer, letter_grade, numeric_score, notes
               FROM run_scores ORDER BY id"""
        ).fetchall()
    finally:
        mconn.close()

    for row in runs:
        meta: dict[str, Any] = {}
        try:
            meta = json.loads(row["metadata"] or "{}")
        except json.JSONDecodeError:
            meta = {}
        ckpt = meta.get("checkpoint") if isinstance(meta.get("checkpoint"), str) else None
        mid = meta.get("matrix_id") if isinstance(meta.get("matrix_id"), str) else None
        upsert_run(
            conn,
            miga_run_id=int(row["id"]),
            seed=int(row["seed"] or 0),
            checkpoint=ckpt,
            matrix_id=mid,
            session_name=row["session_name"],
            run_name=row["run_name"],
            output_path=row["output_path"],
            status=row["status"],
            started_at=row["started_at"],
            seed_categories=_categories_from_meta(meta),
        )
        stats["runs_upserted"] += 1

    for sc in scores:
        rid = int(sc["run_id"])
        if not conn.execute("SELECT 1 FROM run_index WHERE miga_run_id=?", (rid,)).fetchone():
            continue
        link_grade(
            conn,
            miga_run_id=rid,
            source="miga_score",
            ref=str(sc["id"]),
            letter_grade=sc["letter_grade"],
            numeric_score=sc["numeric_score"],
            note=(sc["notes"] or "")[:200],
        )
        stats["scores_linked"] += 1

    conn.commit()
    return stats


def show_run(conn: sqlite3.Connection, miga_run_id: int) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM run_index WHERE miga_run_id=?", (int(miga_run_id),)
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["seed_categories"] = json.loads(d.pop("seed_categories_json") or "[]")
    except json.JSONDecodeError:
        d["seed_categories"] = []
    d["grade_links"] = [
        dict(g)
        for g in conn.execute(
            """SELECT source, ref, letter_grade, numeric_score, note, linked_at
               FROM grade_links WHERE miga_run_id=? ORDER BY linked_at DESC, id DESC""",
            (int(miga_run_id),),
        ).fetchall()
    ]
    return d


def list_runs(
    conn: sqlite3.Connection,
    *,
    seed: int | None = None,
    checkpoint: str | None = None,
    matrix_id: str | None = None,
    has_grade: bool | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    args: list[Any] = []
    if seed is not None:
        clauses.append("r.seed=?")
        args.append(seed)
    if checkpoint:
        clauses.append("r.checkpoint=?")
        args.append(checkpoint)
    if matrix_id:
        clauses.append("r.matrix_id=?")
        args.append(matrix_id)
    if has_grade is True:
        clauses.append(
            "EXISTS (SELECT 1 FROM grade_links g WHERE g.miga_run_id=r.miga_run_id)"
        )
    elif has_grade is False:
        clauses.append(
            "NOT EXISTS (SELECT 1 FROM grade_links g WHERE g.miga_run_id=r.miga_run_id)"
        )
    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"""SELECT r.miga_run_id, r.seed, r.checkpoint, r.matrix_id, r.session_name,
                     r.run_name, r.status, r.started_at,
                     (SELECT COUNT(*) FROM grade_links g WHERE g.miga_run_id=r.miga_run_id) AS grade_count
              FROM run_index r{where}
              ORDER BY r.miga_run_id DESC LIMIT ?"""
    args.append(int(limit))
    return [dict(r) for r in conn.execute(sql, args).fetchall()]


def seeds_not_run_on_checkpoint(
    conn: sqlite3.Connection,
    seeds: list[int],
    checkpoint: str,
) -> list[int]:
    """Which of `seeds` have no run_index row for this checkpoint path."""
    missing = []
    for s in seeds:
        row = conn.execute(
            """SELECT 1 FROM run_index
               WHERE seed=? AND checkpoint=? LIMIT 1""",
            (int(s), checkpoint),
        ).fetchone()
        if not row:
            missing.append(int(s))
    return missing


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    n_runs = conn.execute("SELECT COUNT(*) FROM run_index").fetchone()[0]
    n_links = conn.execute("SELECT COUNT(*) FROM grade_links").fetchone()[0]
    n_graded = conn.execute(
        "SELECT COUNT(DISTINCT miga_run_id) FROM grade_links"
    ).fetchone()[0]
    by_source = [
        dict(r)
        for r in conn.execute(
            """SELECT source, COUNT(*) AS n FROM grade_links
               GROUP BY source ORDER BY n DESC"""
        ).fetchall()
    ]
    top_ckpt = [
        dict(r)
        for r in conn.execute(
            """SELECT checkpoint, COUNT(*) AS n FROM run_index
               WHERE checkpoint IS NOT NULL AND checkpoint!=''
               GROUP BY checkpoint ORDER BY n DESC LIMIT 12"""
        ).fetchall()
    ]
    top_matrix = [
        dict(r)
        for r in conn.execute(
            """SELECT matrix_id, COUNT(*) AS n FROM run_index
               WHERE matrix_id IS NOT NULL AND matrix_id!=''
               GROUP BY matrix_id ORDER BY n DESC LIMIT 12"""
        ).fetchall()
    ]
    return {
        "run_count": n_runs,
        "grade_link_count": n_links,
        "runs_with_grade": n_graded,
        "by_source": by_source,
        "top_checkpoints": top_ckpt,
        "top_matrices": top_matrix,
    }
