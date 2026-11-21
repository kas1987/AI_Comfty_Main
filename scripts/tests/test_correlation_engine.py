import sys
import sqlite3
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gen_intelligence_db import init_db
from correlation_engine import (
    ConfidenceLevel,
    compute_correlations,
    get_findings,
    ingest_run,
)


def _db(tmp_path):
    return init_db(tmp_path / "gi.db")


def _seed(db, feature_name="goodlora.safetensors", scores=None, act="dap"):
    conn = sqlite3.connect(str(db))
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute(
        "INSERT OR IGNORE INTO features (feature_type, feature_value) VALUES ('lora',?)",
        (feature_name,),
    )
    fid = conn.execute(
        "SELECT id FROM features WHERE feature_type='lora' AND feature_value=?",
        (feature_name,),
    ).fetchone()[0]
    for i, s in enumerate(scores or []):
        conn.execute(
            "INSERT INTO feature_scores (feature_id, run_id, score, act, source, scored_at)"
            " VALUES (?,?,?,?,?,?)",
            (fid, f"run_{feature_name}_{i}", s, act, "test", "2026-01-01"),
        )
    conn.commit()
    conn.close()


def test_ingest_run_inserts_features(tmp_path):
    db = _db(tmp_path)
    n = ingest_run(
        db, "r1", [("lora", "foo.safetensors"), ("act", "dap")], 7.5, "dap", "test"
    )
    assert n == 2
    conn = sqlite3.connect(str(db))
    count = conn.execute("SELECT COUNT(*) FROM feature_scores").fetchone()[0]
    conn.close()
    assert count == 2


def test_ingest_run_idempotent(tmp_path):
    db = _db(tmp_path)
    ingest_run(db, "r1", [("lora", "foo.safetensors")], 7.5, "dap", "test")
    n2 = ingest_run(db, "r1", [("lora", "foo.safetensors")], 7.5, "dap", "test")
    assert n2 == 0  # already ingested


def test_compute_correlations_calculates_mean(tmp_path):
    db = _db(tmp_path)
    _seed(db, scores=[8.5] * 10)
    compute_correlations(db)
    conn = sqlite3.connect(str(db))
    row = conn.execute(
        "SELECT mean_score, sample_count FROM correlations WHERE act='dap'"
    ).fetchone()
    conn.close()
    assert row is not None
    assert abs(row[0] - 8.5) < 0.01
    assert row[1] == 10


def test_confidence_grows_with_samples(tmp_path):
    db = _db(tmp_path)
    _seed(db, scores=[8.0] * 20)
    compute_correlations(db)
    conn = sqlite3.connect(str(db))
    row = conn.execute("SELECT confidence FROM correlations").fetchone()
    conn.close()
    # 20 / (20+10) = 0.667
    assert row[0] > 0.6


def test_lift_computed_correctly(tmp_path):
    db = _db(tmp_path)
    # good feature at 9.0, bad feature at 4.0 → population mean ~6.5
    _seed(db, "good.safetensors", scores=[9.0] * 10, act="dap")
    _seed(db, "bad.safetensors", scores=[4.0] * 10, act="dap")
    compute_correlations(db)
    conn = sqlite3.connect(str(db))
    conn.row_factory = sqlite3.Row
    rows = {
        r["feature_value"]: r["lift"]
        for r in conn.execute(
            "SELECT f.feature_value, c.lift FROM correlations c JOIN features f ON f.id=c.feature_id"
        ).fetchall()
    }
    conn.close()
    assert rows["good.safetensors"] > 0
    assert rows["bad.safetensors"] < 0


def test_get_findings_returns_results(tmp_path):
    db = _db(tmp_path)
    _seed(db, "good.safetensors", scores=[9.0] * 15, act="dap")
    _seed(db, "bad.safetensors", scores=[4.0] * 5, act="dap")
    compute_correlations(db)
    findings = get_findings(db, min_confidence=0.3)
    assert len(findings) > 0
    assert any("good" in f["feature_value"] for f in findings)


def test_get_findings_act_filter(tmp_path):
    db = _db(tmp_path)
    _seed(db, "lora_a.safetensors", scores=[9.0] * 10, act="dap")
    _seed(db, "lora_b.safetensors", scores=[9.0] * 10, act="anal")
    compute_correlations(db)
    dap_findings = get_findings(db, min_confidence=0.0, min_abs_lift=0.0, act="dap")
    acts = {f["act"] for f in dap_findings}
    assert acts == {"dap"}


def test_confidence_level_enum():
    assert ConfidenceLevel.from_score(0.2).label == "low"
    assert ConfidenceLevel.from_score(0.55).label == "medium"
    assert ConfidenceLevel.from_score(0.7).label == "high"
    assert ConfidenceLevel.from_score(0.9).label == "very_high"
