"""Seed Library: purpose catalog + usage counts for integer seeds.

Distinct from Seed Role (screening/grid/golden). Run history stays in miga;
this DB caches tags, counts, and last-use fields. Sync is rebuildable.
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    from db_paths import MIGA_DB, SEED_LIBRARY_DB
except ImportError:
    _HUB = Path(__file__).resolve().parents[2]
    SEED_LIBRARY_DB = _HUB / ".80_DBs" / "seed_library.db"
    MIGA_DB = Path(__file__).resolve().parents[1] / "db" / "miga.db"

CATEGORIES: tuple[tuple[str, str, str], ...] = (
    ("base", "Base", "Bare / L0 identity shell; checkpoint prior control"),
    ("type", "Type", "Silhouette / type-coverage boards"),
    ("face", "Face", "Face identity or expression probes"),
    ("bust", "Bust", "Soft size / bust volume axes"),
    ("soft_size", "Soft Size", "Soft Size band calibration"),
    ("hang", "Hang", "Breast hang / shape boards"),
    ("style", "Style", "Style / aesthetic LoRA or look probes"),
    ("act", "Act", "Act / pose sweeps"),
    ("eth", "Eth", "Ethnicity / heritage axes"),
    ("checkpoint_prior", "Checkpoint Prior", "What a ckpt emits with minimal descriptors"),
    ("other", "Other", "Uncategorized or mixed"),
)

CATEGORY_IDS = frozenset(c[0] for c in CATEGORIES)

# matrix_id / session substring → categories to infer
_INFER_RULES: tuple[tuple[re.Pattern[str], tuple[str, ...]], ...] = (
    (re.compile(r"checkpoint_bare_prior", re.I), ("base", "checkpoint_prior")),
    (re.compile(r"type_coverage", re.I), ("type",)),
    (re.compile(r"silhouette_word", re.I), ("type", "soft_size")),
    (re.compile(r"soft[_-]?size|softsize", re.I), ("soft_size", "bust")),
    (re.compile(r"breast_hang|hang_", re.I), ("hang", "bust")),
    (re.compile(r"eth|ethnicity", re.I), ("eth",)),
    (re.compile(r"\bact[_-]|act_sweep", re.I), ("act",)),
    (re.compile(r"face|character_consist", re.I), ("face",)),
    (re.compile(r"style|aesthetic", re.I), ("style",)),
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS seeds (
    value INTEGER PRIMARY KEY,
    note TEXT NOT NULL DEFAULT '',
    preferred_role TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    run_count INTEGER NOT NULL DEFAULT 0,
    last_run_at TEXT,
    last_matrix_id TEXT,
    last_session TEXT
);

CREATE TABLE IF NOT EXISTS categories (
    id TEXT PRIMARY KEY,
    label TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT ''
);

CREATE TABLE IF NOT EXISTS seed_tags (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seed INTEGER NOT NULL REFERENCES seeds(value),
    category_id TEXT NOT NULL REFERENCES categories(id),
    source TEXT NOT NULL DEFAULT 'curated'
        CHECK(source IN ('curated', 'inferred')),
    matrix_id TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    tagged_at TEXT NOT NULL,
    UNIQUE(seed, category_id, matrix_id)
);

CREATE TABLE IF NOT EXISTS seed_uses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    seed INTEGER NOT NULL REFERENCES seeds(value),
    category_id TEXT,
    miga_run_id INTEGER NOT NULL UNIQUE,
    matrix_id TEXT,
    session_name TEXT,
    checkpoint TEXT,
    used_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_seed_tags_category ON seed_tags(category_id);
CREATE INDEX IF NOT EXISTS idx_seed_uses_seed ON seed_uses(seed);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: Path | None = None) -> sqlite3.Connection:
    db = Path(path) if path else SEED_LIBRARY_DB
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(path: Path | None = None) -> Path:
    db = Path(path) if path else SEED_LIBRARY_DB
    conn = connect(db)
    try:
        conn.executescript(SCHEMA)
        for cid, label, desc in CATEGORIES:
            conn.execute(
                """INSERT INTO categories(id, label, description) VALUES(?,?,?)
                   ON CONFLICT(id) DO UPDATE SET label=excluded.label, description=excluded.description""",
                (cid, label, desc),
            )
        conn.commit()
    finally:
        conn.close()
    return db


def ensure_category(conn: sqlite3.Connection, category_id: str) -> None:
    if category_id not in CATEGORY_IDS:
        raise ValueError(f"Unknown category: {category_id!r}; allowed: {sorted(CATEGORY_IDS)}")
    row = conn.execute("SELECT 1 FROM categories WHERE id=?", (category_id,)).fetchone()
    if not row:
        for cid, label, desc in CATEGORIES:
            if cid == category_id:
                conn.execute(
                    "INSERT INTO categories(id, label, description) VALUES(?,?,?)",
                    (cid, label, desc),
                )
                break


def upsert_seed(
    conn: sqlite3.Connection,
    value: int,
    *,
    note: str | None = None,
    preferred_role: str | None = None,
) -> None:
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError("seed must be a non-negative int")
    now = _utc_now()
    existing = conn.execute("SELECT value FROM seeds WHERE value=?", (value,)).fetchone()
    if not existing:
        conn.execute(
            """INSERT INTO seeds(value, note, preferred_role, created_at, updated_at)
               VALUES(?,?,?,?,?)""",
            (value, note or "", preferred_role or "", now, now),
        )
        return
    if note is not None or preferred_role is not None:
        row = conn.execute(
            "SELECT note, preferred_role FROM seeds WHERE value=?", (value,)
        ).fetchone()
        conn.execute(
            """UPDATE seeds SET note=?, preferred_role=?, updated_at=? WHERE value=?""",
            (
                note if note is not None else row["note"],
                preferred_role if preferred_role is not None else row["preferred_role"],
                now,
                value,
            ),
        )


def tag_seed(
    conn: sqlite3.Connection,
    value: int,
    category_id: str,
    *,
    source: str = "curated",
    matrix_id: str = "",
    note: str = "",
) -> None:
    if source not in ("curated", "inferred"):
        raise ValueError("source must be curated or inferred")
    ensure_category(conn, category_id)
    upsert_seed(conn, value)
    mid = matrix_id or ""
    now = _utc_now()
    conn.execute(
        """INSERT INTO seed_tags(seed, category_id, source, matrix_id, note, tagged_at)
           VALUES(?,?,?,?,?,?)
           ON CONFLICT(seed, category_id, matrix_id) DO UPDATE SET
             source=CASE
               WHEN seed_tags.source='curated' THEN 'curated'
               ELSE excluded.source
             END,
             note=CASE
               WHEN excluded.note!='' THEN excluded.note
               ELSE seed_tags.note
             END,
             tagged_at=excluded.tagged_at""",
        (value, category_id, source, mid, note or "", now),
    )
    conn.execute("UPDATE seeds SET updated_at=? WHERE value=?", (now, value))


def untag_seed(
    conn: sqlite3.Connection,
    value: int,
    category_id: str,
    *,
    matrix_id: str = "",
) -> int:
    cur = conn.execute(
        "DELETE FROM seed_tags WHERE seed=? AND category_id=? AND matrix_id=?",
        (value, category_id, matrix_id or ""),
    )
    return cur.rowcount


def infer_categories(matrix_id: str | None, session_name: str | None = None) -> list[str]:
    blob = " ".join(x for x in (matrix_id or "", session_name or "") if x)
    if not blob:
        return []
    found: list[str] = []
    for pat, cats in _INFER_RULES:
        if pat.search(blob):
            for c in cats:
                if c not in found:
                    found.append(c)
    return found


def categories_for_meta(
    meta: dict[str, Any] | None,
    *,
    matrix_id: str | None = None,
    session_name: str | None = None,
) -> list[str]:
    """Prefer explicit metadata.seed_category / seed_categories, else infer."""
    meta = meta or {}
    out: list[str] = []
    raw = meta.get("seed_categories")
    if isinstance(raw, list):
        for c in raw:
            if isinstance(c, str) and c in CATEGORY_IDS and c not in out:
                out.append(c)
    one = meta.get("seed_category")
    if isinstance(one, str) and one in CATEGORY_IDS and one not in out:
        out.append(one)
    if out:
        return out
    mid = matrix_id or meta.get("matrix_id")
    if isinstance(mid, str):
        return infer_categories(mid, session_name)
    return infer_categories(None, session_name)


def record_use(
    conn: sqlite3.Connection,
    *,
    seed: int,
    miga_run_id: int,
    category_id: str | None = None,
    matrix_id: str | None = None,
    session_name: str | None = None,
    checkpoint: str | None = None,
    used_at: str | None = None,
) -> bool:
    """Insert one use. Returns True if new, False if miga_run_id already present."""
    upsert_seed(conn, seed)
    if category_id:
        ensure_category(conn, category_id)
    when = used_at or _utc_now()
    try:
        conn.execute(
            """INSERT INTO seed_uses(seed, category_id, miga_run_id, matrix_id, session_name, checkpoint, used_at)
               VALUES(?,?,?,?,?,?,?)""",
            (
                seed,
                category_id,
                int(miga_run_id),
                matrix_id,
                session_name,
                checkpoint,
                when,
            ),
        )
    except sqlite3.IntegrityError:
        return False
    return True


def refresh_seed_stats(conn: sqlite3.Connection, value: int | None = None) -> None:
    """Recompute run_count / last_* from seed_uses."""
    if value is None:
        seeds = [r["value"] for r in conn.execute("SELECT value FROM seeds").fetchall()]
    else:
        seeds = [value]
    now = _utc_now()
    for s in seeds:
        row = conn.execute(
            """SELECT COUNT(*) AS n,
                      MAX(used_at) AS last_at
               FROM seed_uses WHERE seed=?""",
            (s,),
        ).fetchone()
        last = conn.execute(
            """SELECT matrix_id, session_name FROM seed_uses
               WHERE seed=? ORDER BY used_at DESC, id DESC LIMIT 1""",
            (s,),
        ).fetchone()
        conn.execute(
            """UPDATE seeds SET run_count=?, last_run_at=?, last_matrix_id=?, last_session=?, updated_at=?
               WHERE value=?""",
            (
                int(row["n"] or 0),
                row["last_at"],
                (last["matrix_id"] if last else None),
                (last["session_name"] if last else None),
                now,
                s,
            ),
        )


def sync_from_miga(
    conn: sqlite3.Connection,
    *,
    miga_path: Path | None = None,
) -> dict[str, int]:
    """Ingest generation_runs into seed_uses; infer/curate tags. Rebuildable."""
    miga = Path(miga_path) if miga_path else MIGA_DB
    if not miga.is_file():
        raise FileNotFoundError(f"miga.db not found: {miga}")
    stats = {"rows_seen": 0, "uses_added": 0, "tags_inferred": 0, "seeds_touched": 0}
    touched: set[int] = set()
    mconn = sqlite3.connect(str(miga))
    mconn.row_factory = sqlite3.Row
    try:
        rows = mconn.execute(
            """SELECT id, seed, session_name, started_at, metadata
               FROM generation_runs ORDER BY id"""
        ).fetchall()
    finally:
        mconn.close()

    for row in rows:
        stats["rows_seen"] += 1
        seed = int(row["seed"] or 0)
        meta: dict[str, Any] = {}
        try:
            meta = json.loads(row["metadata"] or "{}")
        except json.JSONDecodeError:
            meta = {}
        matrix_id = meta.get("matrix_id") if isinstance(meta.get("matrix_id"), str) else None
        session = row["session_name"] or ""
        checkpoint = meta.get("checkpoint") if isinstance(meta.get("checkpoint"), str) else None
        cats = categories_for_meta(meta, matrix_id=matrix_id, session_name=session)
        primary = cats[0] if cats else None
        added = record_use(
            conn,
            seed=seed,
            miga_run_id=int(row["id"]),
            category_id=primary,
            matrix_id=matrix_id,
            session_name=session or None,
            checkpoint=checkpoint,
            used_at=row["started_at"] or _utc_now(),
        )
        if added:
            stats["uses_added"] += 1
            touched.add(seed)
            for cat in cats:
                before = conn.execute(
                    """SELECT id FROM seed_tags
                       WHERE seed=? AND category_id=? AND matrix_id=?""",
                    (seed, cat, matrix_id or ""),
                ).fetchone()
                tag_seed(
                    conn,
                    seed,
                    cat,
                    source="inferred",
                    matrix_id=matrix_id or "",
                    note="sync_from_miga",
                )
                if not before:
                    stats["tags_inferred"] += 1
        else:
            touched.add(seed)

    for s in touched:
        refresh_seed_stats(conn, s)
    stats["seeds_touched"] = len(touched)
    conn.commit()
    return stats


def list_seeds(
    conn: sqlite3.Connection,
    *,
    category_id: str | None = None,
    min_runs: int = 0,
) -> list[dict[str, Any]]:
    if category_id:
        ensure_category(conn, category_id)
        rows = conn.execute(
            """SELECT s.* FROM seeds s
               JOIN seed_tags t ON t.seed = s.value
               WHERE t.category_id=? AND s.run_count >= ?
               GROUP BY s.value
               ORDER BY s.run_count DESC, s.value""",
            (category_id, min_runs),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT * FROM seeds WHERE run_count >= ?
               ORDER BY run_count DESC, value""",
            (min_runs,),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["categories"] = [
            x["category_id"]
            for x in conn.execute(
                """SELECT DISTINCT category_id FROM seed_tags
                   WHERE seed=? ORDER BY category_id""",
                (r["value"],),
            ).fetchall()
        ]
        out.append(d)
    return out


def show_seed(conn: sqlite3.Connection, value: int) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM seeds WHERE value=?", (value,)).fetchone()
    if not row:
        return None
    tags = [dict(t) for t in conn.execute(
        """SELECT category_id, source, matrix_id, note, tagged_at
           FROM seed_tags WHERE seed=? ORDER BY category_id, matrix_id""",
        (value,),
    ).fetchall()]
    uses = [dict(u) for u in conn.execute(
        """SELECT miga_run_id, category_id, matrix_id, session_name, checkpoint, used_at
           FROM seed_uses WHERE seed=? ORDER BY used_at DESC, miga_run_id DESC LIMIT 50""",
        (value,),
    ).fetchall()]
    by_cat = {
        r["category_id"] or "(none)": r["n"]
        for r in conn.execute(
            """SELECT category_id, COUNT(*) AS n FROM seed_uses
               WHERE seed=? GROUP BY category_id ORDER BY n DESC""",
            (value,),
        ).fetchall()
    }
    return {
        **dict(row),
        "tags": tags,
        "recent_uses": uses,
        "uses_by_category": by_cat,
    }


def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    n_seeds = conn.execute("SELECT COUNT(*) FROM seeds").fetchone()[0]
    n_uses = conn.execute("SELECT COUNT(*) FROM seed_uses").fetchone()[0]
    by_cat = [
        dict(r)
        for r in conn.execute(
            """SELECT c.id, c.label, COUNT(DISTINCT t.seed) AS seeds_tagged,
                      (SELECT COUNT(*) FROM seed_uses u WHERE u.category_id=c.id) AS uses
               FROM categories c
               LEFT JOIN seed_tags t ON t.category_id = c.id
               GROUP BY c.id
               ORDER BY c.id"""
        ).fetchall()
    ]
    top = [
        dict(r)
        for r in conn.execute(
            """SELECT value, run_count, last_matrix_id FROM seeds
               ORDER BY run_count DESC, value LIMIT 15"""
        ).fetchall()
    ]
    return {
        "seed_count": n_seeds,
        "use_count": n_uses,
        "by_category": by_cat,
        "top_seeds": top,
    }
