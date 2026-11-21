from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[2]
_SCRIPTS = _PIPELINE / "scripts"
for p in (_PIPELINE, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from comfyui_harness.run_index import (  # noqa: E402
    connect,
    init_db,
    link_grade,
    list_runs,
    seeds_not_run_on_checkpoint,
    show_run,
    sync_from_miga,
    upsert_run,
)


def _miga(path: Path) -> Path:
    conn = sqlite3.connect(str(path))
    conn.executescript(
        """
        CREATE TABLE generation_runs (
            id INTEGER PRIMARY KEY,
            seed INTEGER,
            session_name TEXT,
            run_name TEXT,
            output_path TEXT,
            status TEXT,
            started_at TEXT,
            metadata TEXT
        );
        CREATE TABLE run_scores (
            id INTEGER PRIMARY KEY,
            run_id INTEGER,
            scorer TEXT,
            letter_grade TEXT,
            numeric_score REAL,
            notes TEXT
        );
        """
    )
    conn.execute(
        """INSERT INTO generation_runs VALUES
           (1, 918273, 'sess_a', 'r1', 'out/a.png', 'completed', '2026-10-05T12:00:00Z', ?),
           (2, 918273, 'sess_b', 'r2', 'out/b.png', 'completed', '2026-10-05T12:01:00Z', ?),
           (3, 55, 'sess_c', 'r3', NULL, 'pending', '2026-10-05T12:02:00Z', ?)""",
        (
            json.dumps(
                {
                    "matrix_id": "checkpoint_bare_prior",
                    "checkpoint": "Pony\\cyberrealisticPony_v170.safetensors",
                    "seed_categories": ["base", "checkpoint_prior"],
                }
            ),
            json.dumps(
                {
                    "matrix_id": "checkpoint_bare_prior",
                    "checkpoint": "Pony\\ponyRealism_V23.safetensors",
                    "seed_category": "base",
                }
            ),
            json.dumps({"matrix_id": "eth_strip_focus", "checkpoint": "Pony\\cyberrealisticPony_v170.safetensors"}),
        ),
    )
    conn.execute(
        "INSERT INTO run_scores VALUES (10, 1, 'user', 'B', 7.5, 'ok')"
    )
    conn.commit()
    conn.close()
    return path


def test_sync_links_scores_and_lists(tmp_path: Path):
    db = tmp_path / "run_index.db"
    miga = _miga(tmp_path / "miga.db")
    init_db(db)
    conn = connect(db)
    try:
        st = sync_from_miga(conn, miga_path=miga)
        assert st["runs_upserted"] == 3
        assert st["scores_linked"] == 1
        one = show_run(conn, 1)
        assert one["seed"] == 918273
        assert one["seed_categories"] == ["base", "checkpoint_prior"]
        assert one["grade_links"][0]["source"] == "miga_score"
        assert one["grade_links"][0]["ref"] == "10"
        graded = list_runs(conn, has_grade=True)
        assert [r["miga_run_id"] for r in graded] == [1]
        by_seed = list_runs(conn, seed=918273)
        assert len(by_seed) == 2
    finally:
        conn.close()


def test_curated_grades_md_link(tmp_path: Path):
    db = tmp_path / "run_index.db"
    init_db(db)
    conn = connect(db)
    try:
        upsert_run(conn, miga_run_id=9, seed=1, matrix_id="checkpoint_bare_prior")
        link_grade(
            conn,
            miga_run_id=9,
            source="grades_md",
            ref="manual_analysis/matrices/checkpoint_bare_prior/GRADES.md",
            note="board prior lock",
        )
        conn.commit()
        info = show_run(conn, 9)
        assert info["grade_links"][0]["source"] == "grades_md"
    finally:
        conn.close()


def test_missing_seeds_on_checkpoint(tmp_path: Path):
    db = tmp_path / "run_index.db"
    init_db(db)
    conn = connect(db)
    try:
        upsert_run(
            conn,
            miga_run_id=1,
            seed=918273,
            checkpoint="Pony\\cyberrealisticPony_v170.safetensors",
        )
        missing = seeds_not_run_on_checkpoint(
            conn,
            [918273, 55, 440011],
            "Pony\\cyberrealisticPony_v170.safetensors",
        )
        assert missing == [55, 440011]
    finally:
        conn.close()


def test_sync_idempotent(tmp_path: Path):
    db = tmp_path / "run_index.db"
    miga = _miga(tmp_path / "miga.db")
    init_db(db)
    conn = connect(db)
    try:
        sync_from_miga(conn, miga_path=miga)
        sync_from_miga(conn, miga_path=miga)
        n = conn.execute("SELECT COUNT(*) FROM grade_links").fetchone()[0]
        assert n == 1
    finally:
        conn.close()
