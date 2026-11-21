import json
import sqlite3
import sys
import time
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline import (
    archive_check,
    db_write_miga,
    db_write_review_hub,
    idle_check,
    lifecycle_update,
    load_config,
    scan_unscored,
)

# ── Config ────────────────────────────────────────────────────────────────────


def test_load_config_defaults():
    cfg = load_config()
    assert cfg["watcher_enabled"] is False
    assert cfg["archive_after_days"] == 60
    assert cfg["scorer_priority"] == ["lmstudio", "ollama", "metadata"]


def test_load_config_has_all_keys():
    cfg = load_config()
    required = [
        "watcher_enabled",
        "watcher_poll_seconds",
        "archive_after_days",
        "archive_disk_threshold_gb",
        "scorer_priority",
        "lmstudio_url",
        "ollama_url",
        "comfyui_url",
        "harness_docs_path",
        "out_dir",
        "miga_db",
        "review_hub_db",
        "harness_repo",
    ]
    for k in required:
        assert k in cfg, f"missing config key: {k}"


# ── idle_check ────────────────────────────────────────────────────────────────


def test_idle_check_passes_when_queue_empty():
    mock_response = json.dumps({"queue_running": [], "queue_pending": []}).encode()
    with patch("urllib.request.urlopen") as mock_url:
        mock_url.return_value.__enter__ = lambda s: s
        mock_url.return_value.__exit__ = lambda s, *a: False
        mock_url.return_value.read.return_value = mock_response
        assert idle_check("http://127.0.0.1:8188") is True


def test_idle_check_fails_when_queue_busy():
    mock_response = json.dumps(
        {"queue_running": [["x", "abc"]], "queue_pending": []}
    ).encode()
    with patch("urllib.request.urlopen") as mock_url:
        mock_url.return_value.__enter__ = lambda s: s
        mock_url.return_value.__exit__ = lambda s, *a: False
        mock_url.return_value.read.return_value = mock_response
        assert idle_check("http://127.0.0.1:8188") is False


# ── scan_unscored ─────────────────────────────────────────────────────────────


def test_scan_returns_newest_first(tmp_path):
    for name in ["old_s1000_00001_.png", "new_s2000_00001_.png"]:
        p = tmp_path / name
        p.write_bytes(b"\x89PNG\r\n")
        time.sleep(0.02)
    results = scan_unscored(tmp_path, already_scored=set())
    assert results[0].name == "new_s2000_00001_.png"


def test_scan_skips_already_scored(tmp_path):
    p = tmp_path / "dap_s6000_00001_.png"
    p.write_bytes(b"\x89PNG\r\n")
    results = scan_unscored(tmp_path, already_scored={"dap_s6000_00001_.png"})
    assert len(results) == 0


def test_scan_skips_archive_subdir(tmp_path):
    archive_dir = tmp_path / "archive" / "2025-01"
    archive_dir.mkdir(parents=True)
    (archive_dir / "old_img.png").write_bytes(b"\x89PNG\r\n")
    results = scan_unscored(tmp_path, already_scored=set())
    assert len(results) == 0


# ── DB helpers ────────────────────────────────────────────────────────────────

REVIEW_HUB_SCHEMA = """
CREATE TABLE runs (run_id TEXT PRIMARY KEY, source_system TEXT, workflow_name TEXT,
  model_name TEXT, prompt_hash TEXT, created_at TEXT, metadata_json TEXT);
CREATE TABLE assets (asset_id TEXT PRIMARY KEY, run_id TEXT, file_path TEXT,
  file_hash TEXT, width INTEGER, height INTEGER, seed TEXT, created_at TEXT, metadata_json TEXT);
CREATE TABLE scores (score_id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id TEXT,
  scorer_id TEXT, scorer_type TEXT, score_value REAL, score_scale TEXT,
  confidence TEXT, rationale TEXT, labels_json TEXT, created_at TEXT);
CREATE TABLE review_queue (queue_id INTEGER PRIMARY KEY AUTOINCREMENT, asset_id TEXT,
  queue_state TEXT, queue_bucket TEXT, priority INTEGER, assigned_to TEXT,
  notes TEXT, updated_at TEXT);
"""

MIGA_SCHEMA = """
CREATE TABLE generation_runs (id INTEGER PRIMARY KEY, run_name TEXT, session_name TEXT,
  output_path TEXT, status TEXT DEFAULT 'completed', metadata TEXT DEFAULT '{}');
CREATE TABLE run_scores (id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER,
  scorer TEXT, model_used TEXT, letter_grade TEXT, numeric_score REAL,
  dimensions TEXT, artifacts TEXT, notes TEXT, scored_at TEXT);
"""


def _make_review_hub(tmp_path):
    db = tmp_path / "review_hub.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(REVIEW_HUB_SCHEMA)
    conn.commit()
    return db


def _make_miga(tmp_path):
    db = tmp_path / "miga.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(MIGA_SCHEMA)
    conn.execute(
        "INSERT INTO generation_runs VALUES (1,'dap_s6000',NULL,'act_sweep/dap_s6000_00001_.png','completed','{}')"
    )
    conn.commit()
    return db


def test_db_write_review_hub_inserts_score(tmp_path):
    from scorer import ScoreResult

    hub_db = _make_review_hub(tmp_path)
    img = tmp_path / "dap_s6000_00001_.png"
    img.write_bytes(b"\x89PNG\r\n")
    result = ScoreResult("metadata", 7.5, "low", "act_baseline:dap=7.5")
    db_write_review_hub(hub_db, img, result)
    conn = sqlite3.connect(str(hub_db))
    row = conn.execute("SELECT score_value, scorer_type FROM scores LIMIT 1").fetchone()
    assert row[0] == 7.5
    assert row[1] == "metadata"


def test_db_write_miga_inserts_run_score(tmp_path):
    from scorer import ScoreResult

    miga_db = _make_miga(tmp_path)
    img = tmp_path / "dap_s6000_00001_.png"
    result = ScoreResult("metadata", 7.5, "low", "act_baseline")
    db_write_miga(miga_db, img, result)
    conn = sqlite3.connect(str(miga_db))
    row = conn.execute(
        "SELECT numeric_score, scorer FROM run_scores LIMIT 1"
    ).fetchone()
    assert row[0] == 7.5
    assert row[1] == "metadata"


def test_lifecycle_update_sets_scored_state(tmp_path):
    hub_db = _make_review_hub(tmp_path)
    img_id = "test_img_001"
    conn = sqlite3.connect(str(hub_db))
    conn.execute(
        "INSERT INTO review_queue VALUES (NULL,?,?,NULL,0,NULL,NULL,NULL)",
        (img_id, "new"),
    )
    conn.commit()
    lifecycle_update(hub_db, img_id, "scored")
    row = conn.execute(
        "SELECT queue_state FROM review_queue WHERE asset_id=?", (img_id,)
    ).fetchone()
    assert row[0] == "scored"


def test_lifecycle_upserts_when_missing(tmp_path):
    hub_db = _make_review_hub(tmp_path)
    lifecycle_update(hub_db, "brand_new_asset", "scored")
    conn = sqlite3.connect(str(hub_db))
    row = conn.execute(
        "SELECT queue_state FROM review_queue WHERE asset_id='brand_new_asset'"
    ).fetchone()
    assert row[0] == "scored"
