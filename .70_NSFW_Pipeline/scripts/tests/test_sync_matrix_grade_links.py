from __future__ import annotations

import sqlite3
from pathlib import Path

import sys

_PIPELINE = Path(__file__).resolve().parents[2]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from scripts.sync_matrix_grade_links import sync_matrix_grade_links  # noqa: E402


def _index(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE run_index (
            miga_run_id INTEGER PRIMARY KEY, matrix_id TEXT
        );
        CREATE TABLE grade_links (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            miga_run_id INTEGER NOT NULL,
            source TEXT NOT NULL,
            ref TEXT NOT NULL,
            letter_grade TEXT,
            numeric_score REAL,
            note TEXT NOT NULL DEFAULT '',
            linked_at TEXT NOT NULL,
            UNIQUE(miga_run_id, source, ref)
        );
        INSERT INTO run_index VALUES
            (1, 'alpha'), (2, 'alpha'), (3, 'missing');
        """
    )
    conn.commit()
    conn.close()


def test_dry_run_reports_links_without_mutating_index(tmp_path):
    db = tmp_path / "run_index.db"
    matrix_root = tmp_path / "matrices"
    (matrix_root / "alpha").mkdir(parents=True)
    (matrix_root / "alpha" / "GRADES.md").write_text("# alpha\n", encoding="utf-8")
    _index(db)

    result = sync_matrix_grade_links(index_db=db, matrix_root=matrix_root)

    assert result["would_add"] == 2
    assert result["added"] == 0
    assert result["skipped"] == {"missing_grade_file": 1}
    conn = sqlite3.connect(db)
    assert conn.execute("SELECT COUNT(*) FROM grade_links").fetchone()[0] == 0
    conn.close()


def test_apply_adds_canonical_links_and_is_idempotent(tmp_path):
    db = tmp_path / "run_index.db"
    matrix_root = tmp_path / "matrices"
    (matrix_root / "alpha").mkdir(parents=True)
    (matrix_root / "alpha" / "GRADES.md").write_text("# alpha\n", encoding="utf-8")
    _index(db)

    first = sync_matrix_grade_links(index_db=db, matrix_root=matrix_root, apply=True)
    second = sync_matrix_grade_links(index_db=db, matrix_root=matrix_root, apply=True)

    assert first["added"] == 2
    assert second["added"] == 0
    assert second["already_linked"] == 2
    conn = sqlite3.connect(db)
    assert conn.execute(
        "SELECT COUNT(*) FROM grade_links WHERE source='grades_md' AND ref=?",
        ("manual_analysis/matrices/alpha/GRADES.md",),
    ).fetchone()[0] == 2
    conn.close()
