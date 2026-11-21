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

from comfyui_harness import hub_indexes  # noqa: E402
from comfyui_harness.run_index import connect as connect_ri  # noqa: E402
from comfyui_harness.run_index import show_run  # noqa: E402
from comfyui_harness.seed_library import connect as connect_sl  # noqa: E402
from comfyui_harness.seed_library import show_seed  # noqa: E402


def test_index_run_updates_both_dbs(tmp_path: Path, monkeypatch):
    miga = tmp_path / "miga.db"
    seed_db = tmp_path / "seed_library.db"
    run_db = tmp_path / "run_index.db"
    monkeypatch.setattr(hub_indexes, "MIGA_DB", miga)
    monkeypatch.setattr(hub_indexes, "SEED_LIBRARY_DB", seed_db)
    monkeypatch.setattr(hub_indexes, "RUN_INDEX_DB", run_db)

    conn = sqlite3.connect(str(miga))
    conn.execute(
        """CREATE TABLE generation_runs (
            id INTEGER PRIMARY KEY, seed INTEGER, session_name TEXT, run_name TEXT,
            output_path TEXT, status TEXT, started_at TEXT, metadata TEXT)"""
    )
    conn.execute(
        """CREATE TABLE run_scores (
            id INTEGER PRIMARY KEY, run_id INTEGER, letter_grade TEXT,
            numeric_score REAL, notes TEXT)"""
    )
    conn.execute(
        "INSERT INTO generation_runs VALUES (7, 918273, 's', 'r', 'o.png', 'completed', '2026-10-05T12:00:00Z', ?)",
        (
            json.dumps(
                {
                    "matrix_id": "checkpoint_bare_prior",
                    "checkpoint": "Pony\\x.safetensors",
                    "seed_categories": ["base", "checkpoint_prior"],
                }
            ),
        ),
    )
    conn.commit()
    conn.close()

    out = hub_indexes.index_run(7, miga_path=miga)
    assert out["ok"] is True
    sconn = connect_sl(seed_db)
    try:
        info = show_seed(sconn, 918273)
        assert info["run_count"] == 1
        assert "base" in {t["category_id"] for t in info["tags"]}
    finally:
        sconn.close()
    rconn = connect_ri(run_db)
    try:
        run = show_run(rconn, 7)
        assert run["matrix_id"] == "checkpoint_bare_prior"
        assert run["seed_categories"] == ["base", "checkpoint_prior"]
    finally:
        rconn.close()
