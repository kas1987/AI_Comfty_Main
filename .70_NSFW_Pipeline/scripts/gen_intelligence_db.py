"""gen_intelligence_db.py — Schema init for gen_intelligence.db."""

from __future__ import annotations

from pathlib import Path
import sqlite3

DB_TABLES = [
    "features",
    "feature_scores",
    "correlations",
    "user_feedback",
    "ingest_log",
    "run_metadata",
]

SCHEMA = """
CREATE TABLE IF NOT EXISTS features (
    id            INTEGER PRIMARY KEY,
    feature_type  TEXT NOT NULL,
    feature_value TEXT NOT NULL,
    UNIQUE(feature_type, feature_value)
);

CREATE TABLE IF NOT EXISTS feature_scores (
    id         INTEGER PRIMARY KEY,
    feature_id INTEGER NOT NULL REFERENCES features(id),
    run_id     TEXT NOT NULL,
    score      REAL NOT NULL,
    act        TEXT,
    source     TEXT NOT NULL,
    scored_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS correlations (
    id              INTEGER PRIMARY KEY,
    feature_id      INTEGER NOT NULL REFERENCES features(id),
    act             TEXT,
    sample_count    INTEGER NOT NULL DEFAULT 0,
    mean_score      REAL,
    std_dev         REAL,
    population_mean REAL,
    lift            REAL,
    confidence      REAL,
    last_updated    TEXT,
    finding         TEXT,
    UNIQUE(feature_id, act)
);

CREATE TABLE IF NOT EXISTS user_feedback (
    id            INTEGER PRIMARY KEY,
    feature_id    INTEGER REFERENCES features(id),
    act           TEXT,
    feedback_type TEXT NOT NULL,
    note          TEXT,
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingest_log (
    id                 INTEGER PRIMARY KEY,
    run_id             TEXT NOT NULL,
    source             TEXT NOT NULL,
    ingested_at        TEXT NOT NULL,
    features_extracted INTEGER DEFAULT 0,
    UNIQUE(run_id, source)
);

CREATE TABLE IF NOT EXISTS run_metadata (
    id               INTEGER PRIMARY KEY,
    run_id           TEXT NOT NULL UNIQUE,
    source           TEXT NOT NULL,
    act              TEXT,
    score            REAL,
    seed             INTEGER,
    checkpoint       TEXT,
    lora_stack_json  TEXT,
    cfg_scale        REAL,
    steps            INTEGER,
    sampler          TEXT,
    scheduler        TEXT,
    width            INTEGER,
    height           INTEGER,
    positive_prompt  TEXT,
    negative_prompt  TEXT,
    img_path         TEXT,
    folder           TEXT,
    recorded_at      TEXT NOT NULL
);
"""


def init_db(path: Path) -> Path:
    """Create or upgrade gen_intelligence.db. Returns path."""
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    return path
