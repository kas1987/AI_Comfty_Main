import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import sqlite3

from gen_intelligence_db import DB_TABLES, init_db


def test_init_creates_all_tables(tmp_path):
    db = init_db(tmp_path / "gi.db")
    conn = sqlite3.connect(str(db))
    names = {
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
    }
    conn.close()
    for t in DB_TABLES:
        assert t in names, f"missing table: {t}"


def test_init_is_idempotent(tmp_path):
    db = tmp_path / "gi.db"
    init_db(db)
    init_db(db)  # second call must not error


def test_features_unique_constraint(tmp_path):
    db = init_db(tmp_path / "gi.db")
    conn = sqlite3.connect(str(db))
    conn.execute(
        "INSERT INTO features (feature_type, feature_value) VALUES ('lora','foo.safetensors')"
    )
    conn.commit()
    conn.execute(
        "INSERT OR IGNORE INTO features (feature_type, feature_value) VALUES ('lora','foo.safetensors')"
    )
    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM features").fetchone()[0]
    conn.close()
    assert n == 1


def test_ingest_log_unique_constraint(tmp_path):
    db = init_db(tmp_path / "gi.db")
    conn = sqlite3.connect(str(db))
    conn.execute(
        "INSERT INTO ingest_log (run_id, source, ingested_at) VALUES ('r1','miga','2026-01-01')"
    )
    conn.commit()
    conn.execute(
        "INSERT OR IGNORE INTO ingest_log (run_id, source, ingested_at) VALUES ('r1','miga','2026-01-02')"
    )
    conn.commit()
    n = conn.execute("SELECT COUNT(*) FROM ingest_log").fetchone()[0]
    conn.close()
    assert n == 1
