from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[2]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.generation_run import SCHEMA  # noqa: E402
from comfyui_harness.score_evidence import RUN_SCORES_DDL  # noqa: E402
from scripts._score_eth_ultrathin import apply_score_plan, score_plan  # noqa: E402


def _db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    conn.executescript(RUN_SCORES_DDL)
    conn.execute(
        """INSERT INTO generation_runs
           (id, run_name, positive_prompt, seed, status, output_path)
           VALUES (1,'done','p',1,'completed','a.png'),
                  (2,'running','p',2,'running',NULL),
                  (3,'candidate','p',3,'completed','c.png')"""
    )
    conn.execute(
        "INSERT INTO run_scores (run_id, scorer, letter_grade, numeric_score) VALUES (1,'user','S',8)"
    )
    conn.commit()
    conn.close()


def _score(run_id: int) -> dict:
    return {"run_id": run_id, "key": f"card-{run_id}", "eth": 8, "pose": 9, "overall": 8.5, "notes": "clear"}


def test_plan_skips_scored_missing_and_nonterminal_runs(tmp_path):
    db = tmp_path / "miga.db"
    _db(db)
    plan = score_plan({"scores": [_score(1), _score(2), _score(3), _score(4)]}, db)
    assert [row["run_id"] for row in plan["candidates"]] == [3]
    assert plan["skipped"] == {
        "already_scored": 1,
        "missing_run": 1,
        "run_not_completed_with_output": 1,
    }


def test_apply_imports_missing_score_once_and_preserves_provenance(tmp_path):
    db = tmp_path / "miga.db"
    _db(db)
    data = {
        "reviewer": "agent_visual",
        "source": "human",
        "reviewed_at": "2026-10-03T16:20:00Z",
        "scores": [_score(3)],
    }
    plan = score_plan(data, db)

    ids = apply_score_plan(data, plan, db)
    second_plan = score_plan(data, db)

    assert len(ids) == 1
    assert second_plan["candidates"] == []
    assert second_plan["skipped"] == {"already_scored": 1}
    conn = sqlite3.connect(db)
    artifacts, dimensions, notes = conn.execute(
        "SELECT artifacts, dimensions, notes FROM run_scores WHERE run_id=3"
    ).fetchone()
    conn.close()
    assert json.loads(artifacts)["reviewer"] == "agent_visual"
    assert json.loads(artifacts)["source"] == "human"
    assert json.loads(artifacts)["score_record"].endswith("eth_bare_ultrathin/SCORES.json")
    assert json.loads(dimensions) == {"_source": "human", "ethnicity": 8.0, "pose": 9.0}
    assert notes == "eth_bare_ultrathin L0 | card-3 | clear"
