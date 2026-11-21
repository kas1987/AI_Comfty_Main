from __future__ import annotations

import sqlite3
from pathlib import Path
import sys

_PIPELINE = Path(__file__).resolve().parents[2]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from scripts.audit_matrix_closeout import (  # noqa: E402
    _audit_grade,
    _miga_ids_from_evidence,
    _verify_miga_evidence,
    _verify_sweep_batch,
    audit_matrix_closeout,
    audit_sweep_batches,
)


def _complete_closeout() -> str:
    return """# example grades

### Batch closeout
- Question / matrix or sweep ID: example
- Scope: 2 runs
- Evidence: run IDs 1, 2
- Evaluator and rubric/version: human v1
- Readout: arm A held
- Claim and limits: supports this lock only
- Confidence: moderate; repeated in two runs
- Status / disposition: provisional
- Consolidated into: cookbook (draft)
- Next slice: held-out seed confirmation
"""


def test_audit_requires_all_closeout_fields():
    result = _audit_grade(_complete_closeout())
    assert result == {"missing": [], "placeholder": []}


def test_audit_reports_missing_and_placeholder_values():
    markdown = _complete_closeout().replace("- Next slice: held-out seed confirmation", "- Next slice: TBD")
    markdown = markdown.replace("- Confidence: moderate; repeated in two runs\n", "")
    result = _audit_grade(markdown)
    assert result["missing"] == ["Confidence"]
    assert result["placeholder"] == ["Next slice"]


def test_audit_reports_missing_grade_files(tmp_path):
    (tmp_path / "graded").mkdir()
    (tmp_path / "graded" / "GRADES.md").write_text(_complete_closeout(), encoding="utf-8")
    (tmp_path / "open").mkdir()
    result = audit_matrix_closeout(tmp_path)
    assert result["matrix_count"] == 2
    assert result["with_grade_file"] == 1
    assert result["missing_grade_file"] == 1
    open_board = next(row for row in result["boards"] if row["matrix_id"] == "open")
    assert open_board["missing"] == ["GRADES.md"]


def test_miga_id_parser_supports_ranges_and_explicit_id_lists():
    ids, errors = _miga_ids_from_evidence(
        "Miga run IDs `10\u201312`, `15` and 18; other run count 99."
    )
    assert ids == [10, 11, 12, 15, 18]
    assert errors == []


def test_miga_id_parser_rejects_unsafe_or_reversed_ranges():
    ids, errors = _miga_ids_from_evidence("Miga IDs 20-10; Miga IDs 1-6000")
    assert ids == []
    assert errors == ["invalid run-ID range 20-10", "run-ID range 1-6000 exceeds 5000 IDs"]


def test_evidence_verifier_checks_run_existence_and_matrix_ownership(tmp_path):
    matrix_root = tmp_path / "matrices"
    board = matrix_root / "example"
    board.mkdir(parents=True)
    (board / "GRADES.md").write_text(
        _complete_closeout().replace("run IDs 1, 2", "Miga run IDs `1\u20133`"),
        encoding="utf-8",
    )
    db_path = tmp_path / "miga.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE generation_runs (id INTEGER PRIMARY KEY, metadata TEXT)")
    conn.executemany(
        "INSERT INTO generation_runs(id, metadata) VALUES(?, ?)",
        [(1, '{"matrix_id":"example"}'), (2, '{"matrix_id":"other"}')],
    )
    conn.commit()
    conn.close()

    result = audit_matrix_closeout(matrix_root, miga_db=db_path)
    evidence = result["boards"][0]["miga_evidence"]
    assert evidence["status"] == "mismatch"
    assert evidence["referenced_run_ids"] == [1, 2, 3]
    assert evidence["missing_run_ids"] == [3]
    assert evidence["matrix_mismatches"] == {"2": "other"}
    assert result["miga_evidence_status_counts"] == {"mismatch": 1}


def test_evidence_verifier_reports_unknown_matrix_metadata(tmp_path):
    db_path = tmp_path / "miga.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE generation_runs (id INTEGER PRIMARY KEY, metadata TEXT)")
    conn.execute("INSERT INTO generation_runs(id, metadata) VALUES(1, '{}')")
    conn.commit()
    conn.close()

    result = _verify_miga_evidence("Miga IDs 1", "example", db_path)
    assert result["status"] == "partially_verified"
    assert result["matrix_id_unknown_run_ids"] == [1]


def test_evidence_verifier_accepts_explicitly_reused_parent_run_ids(tmp_path):
    db_path = tmp_path / "miga.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE generation_runs (id INTEGER PRIMARY KEY, metadata TEXT)")
    conn.executemany(
        "INSERT INTO generation_runs(id, metadata) VALUES(?, ?)",
        [(1, '{"matrix_id":"example"}'), (2, '{"matrix_id":"parent"}')],
    )
    conn.commit()
    conn.close()

    result = _verify_miga_evidence(
        "Miga run IDs 1; reused parent Miga runs 2", "example", db_path
    )
    assert result["status"] == "verified_with_related_runs"
    assert result["matrix_mismatches"] == {}
    assert result["related_matrix_run_ids"] == {"2": "parent"}


def test_evidence_verifier_reports_uncited_rows_and_plan_gap(tmp_path):
    db_path = tmp_path / "miga.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE generation_runs (id INTEGER PRIMARY KEY, metadata TEXT)")
    conn.executemany(
        "INSERT INTO generation_runs(id, metadata) VALUES(?, ?)",
        [(1, '{"matrix_id":"example"}'), (2, '{"matrix_id":"example"}')],
    )
    conn.commit()
    conn.close()

    result = _verify_miga_evidence(
        "Miga IDs 1", "example", db_path, scope="3 planned Generation Runs"
    )
    assert result["status"] == "verified"
    assert result["matrix_run_row_count"] == 2
    assert result["cited_matrix_run_row_count"] == 1
    assert result["uncited_matrix_run_ids"] == [2]
    assert result["declared_planned_run_count"] == 3
    assert result["coverage_status"] == "partial_vs_declared_plan"


def test_sweep_evidence_verifier_checks_exact_batch_and_run_linkage(tmp_path):
    db_path = tmp_path / "miga.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE generation_runs (id INTEGER PRIMARY KEY, metadata TEXT)")
    conn.executemany(
        "INSERT INTO generation_runs(id, metadata) VALUES(?, ?)",
        [
            (31, '{"sweep_id":"act_sweep","sweep_batch_id":"act_sweep_test"}'),
            (32, '{"sweep_id":"act_sweep","sweep_batch_id":"act_sweep_test"}'),
            (33, '{"sweep_id":"act_sweep","sweep_batch_id":"other_batch"}'),
        ],
    )
    conn.commit()
    conn.close()
    batch = tmp_path / "BATCH_act_sweep_test.md"
    content = _complete_closeout().replace("run IDs 1, 2", "Miga run IDs `31–32`")
    batch.write_text(content, encoding="utf-8")
    result = _verify_sweep_batch(content, batch, db_path)
    assert result["status"] == "verified"
    assert result["coverage_status"] == "all_recorded_batch_runs_cited"
    assert result["referenced_run_ids"] == [31, 32]


def test_sweep_audit_finds_nested_batches_and_missing_fields(tmp_path):
    lane = tmp_path / "act_sweep"
    lane.mkdir()
    (lane / "BATCH_x.md").write_text(
        "# Batch\n\n### Batch closeout\n- Scope: 1 planned run\n", encoding="utf-8"
    )
    result = audit_sweep_batches(tmp_path)
    assert result["sweep_batch_count"] == 1
    assert result["incomplete_closeout"] == 1
    assert "Evidence" in result["batches"][0]["missing"]


def test_sweep_audit_distinguishes_existing_legacy_ids_from_batch_verified_ids(tmp_path):
    db_path = tmp_path / "miga.db"
    conn = sqlite3.connect(db_path)
    conn.execute("CREATE TABLE generation_runs (id INTEGER PRIMARY KEY, metadata TEXT)")
    conn.executemany(
        "INSERT INTO generation_runs(id, metadata) VALUES(?, ?)",
        [(41, '{"checkpoint":"legacy"}'), (42, '{"sweep_batch_id":"different"}')],
    )
    conn.commit()
    conn.close()
    batch = tmp_path / "BATCH_legacy_subset.md"
    content = _complete_closeout().replace("run IDs 1, 2", "Miga run IDs 41, 42")
    batch.write_text(content, encoding="utf-8")
    result = _verify_sweep_batch(content, batch, db_path)
    assert result["status"] == "mismatch"
    assert result["unscoped_run_ids"] == [41]
    assert result["batch_mismatches"] == {"42": "different"}

    content = _complete_closeout().replace("run IDs 1, 2", "Miga run IDs 41")
    result = _verify_sweep_batch(content, batch, db_path)
    assert result["status"] == "legacy_ids_exist_unscoped"
    assert result["coverage_status"] == "legacy_cited_runs_no_batch_tag"
