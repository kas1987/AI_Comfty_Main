from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from scripts.sync_review_provenance import apply_provenance_sync, plan_provenance_sync


def _fixture(tmp_path: Path, *, source: str = "human", artifacts: str | None = None):
    db = tmp_path / "miga.db"
    conn = sqlite3.connect(db)
    conn.executescript(
        """
        CREATE TABLE run_scores (
            id INTEGER PRIMARY KEY,
            run_id INTEGER NOT NULL,
            scorer TEXT NOT NULL,
            dimensions TEXT,
            artifacts TEXT
        );
        """
    )
    conn.execute(
        "INSERT INTO run_scores VALUES (10, 7, 'user', ?, ?)",
        (json.dumps({"_source": source, "ethnicity": 8.0}), artifacts),
    )
    conn.commit()
    conn.close()
    root = tmp_path / "matrices"
    directory = root / "example"
    directory.mkdir(parents=True)
    (directory / "SCORES.json").write_text(
        json.dumps({
            "reviewer": "agent_visual",
            "source": "human",
            "reviewed_at": "2026-10-03T17:00:00Z",
            "scores": [{"run_id": 7, "overall": 8.0}],
        }),
        encoding="utf-8",
    )
    return db, root


def test_plan_matches_source_and_preserves_existing_artifacts(tmp_path):
    db, root = _fixture(tmp_path, artifacts=json.dumps({"existing": "preserve"}))
    plan = plan_provenance_sync(miga_db=db, matrix_root=root)
    assert plan["would_update"] == 1
    assert plan["candidates"][0]["artifacts"]["existing"] == "preserve"
    assert plan["candidates"][0]["artifacts"]["reviewer"] == "agent_visual"


def test_apply_and_rerun_are_idempotent(tmp_path):
    db, root = _fixture(tmp_path)
    plan = plan_provenance_sync(miga_db=db, matrix_root=root)
    assert apply_provenance_sync(plan, miga_db=db)["updated_count"] == 1
    second = plan_provenance_sync(miga_db=db, matrix_root=root)
    assert second["already_linked"] == 1
    assert second["would_update"] == 0
    conn = sqlite3.connect(db)
    artifacts = json.loads(conn.execute("SELECT artifacts FROM run_scores WHERE id=10").fetchone()[0])
    conn.close()
    assert artifacts["score_record"] == "manual_analysis/matrices/example/SCORES.json"
    assert artifacts["source"] == "human"


def test_plan_skips_source_mismatch(tmp_path):
    db, root = _fixture(tmp_path, source="vlm")
    plan = plan_provenance_sync(miga_db=db, matrix_root=root)
    assert plan["would_update"] == 0
    assert plan["skipped"] == {"score_source_mismatch": 1}
