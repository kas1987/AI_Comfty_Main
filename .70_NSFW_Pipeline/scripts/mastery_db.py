"""mastery_db.py — SQLite schema for the Golden Seed Mastery Loop."""

from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS candidates (
    id                   INTEGER PRIMARY KEY,
    act                  TEXT NOT NULL,
    ethnicity            TEXT NOT NULL,
    prompt_key           TEXT NOT NULL,
    positive_fragment    TEXT NOT NULL,
    negative_fragment    TEXT NOT NULL DEFAULT '',
    seed1                INTEGER NOT NULL,
    seed2                INTEGER NOT NULL,
    status               TEXT NOT NULL DEFAULT 'active',
    total_attempts       INTEGER NOT NULL DEFAULT 0,
    consecutive_failures INTEGER NOT NULL DEFAULT 0,
    best_avg_score       REAL,
    notes                TEXT,
    created_at           TEXT NOT NULL,
    updated_at           TEXT NOT NULL,
    UNIQUE(act, ethnicity, prompt_key)
);

CREATE TABLE IF NOT EXISTS batches (
    id           INTEGER PRIMARY KEY,
    batch_id     TEXT NOT NULL UNIQUE,
    loop_number  INTEGER NOT NULL DEFAULT 1,
    status       TEXT NOT NULL DEFAULT 'pending',
    created_at   TEXT NOT NULL,
    scored_at    TEXT
);

CREATE TABLE IF NOT EXISTS attempts (
    id           INTEGER PRIMARY KEY,
    batch_id     TEXT NOT NULL REFERENCES batches(batch_id),
    candidate_id INTEGER NOT NULL REFERENCES candidates(id),
    seed         INTEGER NOT NULL,
    score        REAL,
    img_path     TEXT,
    run_id       TEXT,
    status       TEXT NOT NULL DEFAULT 'pending',
    created_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS gold_library (
    id                 INTEGER PRIMARY KEY,
    candidate_id       INTEGER NOT NULL REFERENCES candidates(id),
    act                TEXT NOT NULL,
    ethnicity          TEXT NOT NULL,
    prompt_key         TEXT NOT NULL,
    seed1              INTEGER NOT NULL,
    seed2              INTEGER NOT NULL,
    avg_score          REAL NOT NULL,
    positive_fragment  TEXT NOT NULL,
    negative_fragment  TEXT NOT NULL DEFAULT '',
    full_positive      TEXT,
    full_negative      TEXT,
    lora_stack_json    TEXT,
    checkpoint         TEXT,
    cfg_scale          REAL,
    steps              INTEGER,
    sampler            TEXT,
    scheduler          TEXT,
    promoted_at        TEXT NOT NULL,
    notes              TEXT
);

CREATE TABLE IF NOT EXISTS failure_log (
    id              INTEGER PRIMARY KEY,
    candidate_id    INTEGER NOT NULL REFERENCES candidates(id),
    act             TEXT NOT NULL,
    ethnicity       TEXT NOT NULL,
    prompt_key      TEXT NOT NULL,
    attempts        INTEGER NOT NULL,
    max_score       REAL,
    failure_reason  TEXT,
    documented_at   TEXT NOT NULL
);
"""


def init_db(path: Path) -> Path:
    """Create or upgrade mastery.db. Returns path."""
    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(SCHEMA)
    conn.commit()
    conn.close()
    return path
