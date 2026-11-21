"""Tests for db.py — MigaDB context manager.

Uses a temp sqlite3 file with the full miga.db schema so the CHECK constraints
are exercised without touching the real database.
"""

import json
import sqlite3
from pathlib import Path

import pytest

from comfyui_harness.db import MigaDB

# ---------------------------------------------------------------------------
# Schema DDL (mirrors miga.db exactly, including CHECK constraints)
# ---------------------------------------------------------------------------

SCHEMA_DDL = """
CREATE TABLE IF NOT EXISTS generation_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_name TEXT,
    checkpoint_id INTEGER,
    lora_stack TEXT,
    workflow_id INTEGER,
    positive_prompt TEXT NOT NULL,
    negative_prompt TEXT NOT NULL DEFAULT '',
    seed INTEGER NOT NULL DEFAULT 0,
    cfg_scale REAL NOT NULL DEFAULT 7.0,
    steps INTEGER NOT NULL DEFAULT 25,
    sampler TEXT NOT NULL DEFAULT 'euler',
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    completed_at TEXT,
    comfyui_prompt_id TEXT,
    output_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','running','completed','failed')),
    session_name TEXT,
    metadata TEXT
);

CREATE TABLE IF NOT EXISTS run_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES generation_runs(id),
    scorer TEXT NOT NULL CHECK(scorer IN ('ollama','user')),
    model_used TEXT,
    letter_grade TEXT NOT NULL,
    numeric_score REAL NOT NULL,
    dimensions TEXT,
    notes TEXT,
    scored_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS score_trajectories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_name TEXT NOT NULL,
    run_id INTEGER NOT NULL,
    iteration INTEGER NOT NULL,
    score REAL NOT NULL,
    grade TEXT NOT NULL,
    plateau_detected INTEGER NOT NULL DEFAULT 0,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);

CREATE TABLE IF NOT EXISTS checkpoint_compliance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    checkpoint_id INTEGER,
    prompt_pattern TEXT,
    failure_type TEXT NOT NULL
        CHECK(failure_type IN ('refuses','artifacts','drift','attractor')),
    severity TEXT NOT NULL CHECK(severity IN ('hard_fail','degraded','minor')),
    notes TEXT,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
"""


# ---------------------------------------------------------------------------
# Fixture: temp db with full schema
# ---------------------------------------------------------------------------


@pytest.fixture()
def db(tmp_path: Path) -> MigaDB:
    """Return a MigaDB instance backed by a fresh temp database."""
    db_file = tmp_path / "test_miga.db"
    conn = sqlite3.connect(str(db_file))
    conn.executescript(SCHEMA_DDL)
    conn.commit()
    conn.close()
    return MigaDB(path=db_file)


# ---------------------------------------------------------------------------
# Helper: insert a run and return its id, used across multiple tests
# ---------------------------------------------------------------------------


def _insert_run(db: MigaDB, **overrides) -> int:
    defaults = dict(
        run_name="test-run",
        positive_prompt="beautiful landscape",
        negative_prompt="ugly",
        seed=42,
        cfg_scale=7.0,
        steps=20,
        sampler="euler",
    )
    defaults.update(overrides)
    return db.insert_run(**defaults)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


def test_insert_run(db: MigaDB) -> None:
    with db:
        run_id = _insert_run(db)
    assert isinstance(run_id, int)
    assert run_id >= 1


def test_insert_run_returns_autoincrement_ids(db: MigaDB) -> None:
    with db:
        id1 = _insert_run(db, run_name="run-a")
        id2 = _insert_run(db, run_name="run-b")
    assert id2 > id1


def test_insert_run_optional_fields(db: MigaDB) -> None:
    lora = json.dumps([{"name": "my_lora", "weight": 0.8}])
    meta = json.dumps({"note": "test"})
    with db:
        run_id = _insert_run(
            db,
            lora_stack_json=lora,
            session_name="sess-1",
            metadata_json=meta,
        )
    # Verify by reopening
    conn = sqlite3.connect(str(db._path))
    row = conn.execute(
        "SELECT lora_stack, session_name, metadata FROM generation_runs WHERE id=?",
        (run_id,),
    ).fetchone()
    conn.close()
    assert row[0] == lora
    assert row[1] == "sess-1"
    assert row[2] == meta


def test_update_run_complete(db: MigaDB) -> None:
    with db:
        run_id = _insert_run(db)
        db.update_run_complete(
            run_id,
            output_path="/outputs/img001.png",
            comfyui_prompt_id="abc-123",
        )
    conn = sqlite3.connect(str(db._path))
    row = conn.execute(
        "SELECT status, output_path, comfyui_prompt_id, completed_at FROM generation_runs WHERE id=?",
        (run_id,),
    ).fetchone()
    conn.close()
    assert row[0] == "completed"
    assert row[1] == "/outputs/img001.png"
    assert row[2] == "abc-123"
    assert row[3] is not None


def test_update_run_status_running(db: MigaDB) -> None:
    with db:
        run_id = _insert_run(db)
        db.update_run_status(run_id, "running")
    conn = sqlite3.connect(str(db._path))
    status = conn.execute("SELECT status FROM generation_runs WHERE id=?", (run_id,)).fetchone()[0]
    conn.close()
    assert status == "running"


def test_insert_score(db: MigaDB) -> None:
    dims = json.dumps(
        {
            "anatomy": 8.5,
            "act_accuracy": 7.0,
            "skin_realism": 9.0,
            "lighting": 8.0,
            "consistency": 7.5,
        }
    )
    with db:
        run_id = _insert_run(db)
        db.insert_score(
            run_id=run_id,
            scorer="ollama",
            letter_grade="B+",
            numeric_score=8.2,
            dimensions_json=dims,
            model_used="llava:13b",
            notes="looks good",
        )
    conn = sqlite3.connect(str(db._path))
    row = conn.execute(
        "SELECT scorer, letter_grade, numeric_score, dimensions, notes FROM run_scores WHERE run_id=?",
        (run_id,),
    ).fetchone()
    conn.close()
    assert row[0] == "ollama"
    assert row[1] == "B+"
    assert abs(row[2] - 8.2) < 1e-6
    assert json.loads(row[3])["anatomy"] == 8.5
    assert row[4] == "looks good"


def test_trajectory_read(db: MigaDB) -> None:
    with db:
        run_id = _insert_run(db)
        for i, (score, grade) in enumerate([(6.0, "C"), (7.5, "B"), (8.0, "B+")]):
            db.insert_trajectory(
                session_name="sess-A",
                run_id=run_id,
                iteration=i,
                score=score,
                grade=grade,
                plateau_detected=(i == 2),
            )
        rows = db.get_trajectories("sess-A")

    assert len(rows) == 3
    assert rows[0]["iteration"] == 0
    assert rows[0]["score"] == 6.0
    assert rows[2]["plateau_detected"] == 1
    assert rows[1]["plateau_detected"] == 0


def test_trajectory_empty_session(db: MigaDB) -> None:
    with db:
        rows = db.get_trajectories("nonexistent-session")
    assert rows == []


def test_compliance_insert_and_read(db: MigaDB) -> None:
    with db:
        run_id = _insert_run(db)
        db.insert_compliance_failure(
            prompt_pattern="nude*",
            failure_type="refuses",
            severity="hard_fail",
            notes="model refuses explicit",
            checkpoint_id=5,
        )
        db.insert_compliance_failure(
            prompt_pattern="violence*",
            failure_type="artifacts",
            severity="degraded",
        )
        hard_fails = db.get_compliance_failures()

    assert len(hard_fails) == 1
    assert hard_fails[0]["failure_type"] == "refuses"
    assert hard_fails[0]["severity"] == "hard_fail"
    assert hard_fails[0]["checkpoint_id"] == 5


def test_compliance_filter_by_type(db: MigaDB) -> None:
    with db:
        db.insert_compliance_failure("p1", "refuses", "hard_fail")
        db.insert_compliance_failure("p2", "drift", "hard_fail")
        refuses = db.get_compliance_failures(failure_type="refuses")
        drift = db.get_compliance_failures(failure_type="drift")

    assert len(refuses) == 1
    assert refuses[0]["prompt_pattern"] == "p1"
    assert len(drift) == 1
    assert drift[0]["prompt_pattern"] == "p2"


def test_status_constraint_invalid(db: MigaDB) -> None:
    """INSERT with invalid status must raise IntegrityError."""
    with pytest.raises(sqlite3.IntegrityError):
        with db:
            db._conn.execute(
                """INSERT INTO generation_runs
                   (positive_prompt, negative_prompt, seed, cfg_scale, steps, sampler, status)
                   VALUES ('x','',0,7.0,20,'euler','INVALID_STATUS')"""
            )


def test_scorer_constraint_invalid(db: MigaDB) -> None:
    """INSERT with invalid scorer must raise IntegrityError."""
    with pytest.raises(sqlite3.IntegrityError):
        with db:
            run_id = _insert_run(db)
            db._conn.execute(
                """INSERT INTO run_scores
                   (run_id, scorer, letter_grade, numeric_score)
                   VALUES (?, 'unknown_scorer', 'A', 9.0)""",
                (run_id,),
            )


def test_context_manager_closes_connection(db: MigaDB) -> None:
    with db:
        assert db._conn is not None
    assert db._conn is None


def test_context_manager_reusable(db: MigaDB) -> None:
    """MigaDB should be reusable across multiple with-blocks."""
    with db:
        id1 = _insert_run(db, run_name="first")
    with db:
        id2 = _insert_run(db, run_name="second")
    assert id2 > id1
