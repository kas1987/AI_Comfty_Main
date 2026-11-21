"""L0 tests for consistency.py — checkpoint compliance enforcement."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from comfyui_harness.consistency import (
    ACT_ACCURACY_ATTRACTOR_THRESHOLD,
    ANATOMY_ARTIFACTS_THRESHOLD,
    ComplianceResult,
    check_output,
)

_SCHEMA = """
CREATE TABLE checkpoint_compliance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    checkpoint_id INTEGER,
    prompt_pattern TEXT,
    failure_type TEXT NOT NULL CHECK(failure_type IN ('refuses','artifacts','drift','attractor')),
    severity TEXT NOT NULL CHECK(severity IN ('hard_fail','degraded','minor')),
    notes TEXT,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE generation_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    positive_prompt TEXT NOT NULL, negative_prompt TEXT NOT NULL DEFAULT '',
    seed INTEGER NOT NULL DEFAULT 0, cfg_scale REAL NOT NULL DEFAULT 7.0,
    steps INTEGER NOT NULL DEFAULT 25, sampler TEXT NOT NULL DEFAULT 'euler',
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','running','completed','failed'))
);
"""


@pytest.fixture
def tmp_db(tmp_path: Path):
    db_path = tmp_path / "test.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(_SCHEMA)
    conn.commit()
    conn.close()
    return db_path


def _make_db(db_path: Path):
    from comfyui_harness.db import MigaDB

    return MigaDB(path=db_path)


GOOD_DIMS = {
    "anatomy": 8.0,
    "act_accuracy": 8.0,
    "skin_realism": 8.0,
    "lighting": 8.0,
    "consistency": 8.0,
}


def test_pass_on_clean_output(tmp_db: Path) -> None:
    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "anal", GOOD_DIMS, db)
    assert result.passed is True
    assert result.failure_type is None
    assert result.severity is None


def test_hard_fail_blocks(tmp_db: Path) -> None:
    # Pre-insert a hard_fail row
    conn = sqlite3.connect(str(tmp_db))
    conn.execute(
        "INSERT INTO checkpoint_compliance (prompt_pattern, failure_type, severity, notes) "
        "VALUES ('ckpt/anal', 'refuses', 'hard_fail', 'model refuses NSFW')"
    )
    conn.commit()
    conn.close()

    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "anal", GOOD_DIMS, db)
    assert result.passed is False
    assert result.severity == "hard_fail"
    assert result.failure_type == "refuses"


def test_attractor_auto_recorded(tmp_db: Path) -> None:
    dims = {**GOOD_DIMS, "act_accuracy": 1.5}  # below threshold
    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "anal", dims, db)

    assert result.passed is False
    assert result.failure_type == "attractor"
    assert result.severity == "degraded"

    # Verify row was persisted
    conn = sqlite3.connect(str(tmp_db))
    rows = conn.execute("SELECT failure_type, severity FROM checkpoint_compliance").fetchall()
    conn.close()
    assert len(rows) == 1
    assert rows[0] == ("attractor", "degraded")


def test_anatomy_artifacts_logged_but_passes(tmp_db: Path) -> None:
    dims = {**GOOD_DIMS, "anatomy": 2.0}  # below anatomy threshold
    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "anal", dims, db)

    # Minor artifacts: logged but does NOT block
    assert result.passed is True
    assert result.failure_type == "artifacts"
    assert result.severity == "minor"

    conn = sqlite3.connect(str(tmp_db))
    rows = conn.execute("SELECT failure_type, severity FROM checkpoint_compliance").fetchall()
    conn.close()
    assert rows[0] == ("artifacts", "minor")


def test_empty_llava_dims_passes(tmp_db: Path) -> None:
    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "anal", {}, db)
    assert result.passed is True
    assert result.failure_type is None


def test_multiple_good_dims_no_failures(tmp_db: Path) -> None:
    dims = {
        "anatomy": 9.0,
        "act_accuracy": 9.0,
        "skin_realism": 9.0,
        "lighting": 9.0,
        "consistency": 9.0,
    }
    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "cowgirl", dims, db)
    assert result.passed is True


def test_attractor_threshold_boundary(tmp_db: Path) -> None:
    # Exactly at threshold — should NOT trigger (< not <=)
    dims = {**GOOD_DIMS, "act_accuracy": ACT_ACCURACY_ATTRACTOR_THRESHOLD}
    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "anal", dims, db)
    assert result.passed is True


def test_anatomy_threshold_boundary(tmp_db: Path) -> None:
    # Exactly at anatomy threshold — should NOT trigger (< not <=)
    dims = {**GOOD_DIMS, "anatomy": ANATOMY_ARTIFACTS_THRESHOLD}
    db = _make_db(tmp_db)
    with db:
        result = check_output("ckpt.safetensors", "anal", dims, db)
    assert result.passed is True
