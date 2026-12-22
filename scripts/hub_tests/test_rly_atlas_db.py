"""Hermetic tests for the frozen RLY Atlas SQLite projection (ADR 0024)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import sys

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_rly_atlas import main as audit_main  # noqa: E402
from rly_atlas_db import (  # noqa: E402
    DEFAULT_DDL_PATH,
    DEFAULT_RLY_DIR,
    REQUIRED_VIEWS,
    _ro_uri,
    build_rly_atlas_db,
    main as db_main,
    verify_rly_atlas_db,
)


def _copy_rly(tmp_path: Path) -> Path:
    dest = tmp_path / "rly"
    shutil.copytree(DEFAULT_RLY_DIR, dest)
    return dest


def test_build_and_verify_are_clean_and_byte_deterministic(tmp_path: Path) -> None:
    db1 = tmp_path / "a" / "rly_atlas.db"
    db2 = tmp_path / "b" / "rly_atlas.db"
    r1 = build_rly_atlas_db(db_path=db1)
    r2 = build_rly_atlas_db(db_path=db2)

    assert r1["built_from_sha256"] == r2["built_from_sha256"]
    assert r1["ddl_sha256"] == r2["ddl_sha256"]
    assert r1["db_sha256"] == r2["db_sha256"], "frozen SQLite builds must be byte-deterministic"
    assert r1["counts"] == {
        "profiles": 82,
        "locks": 51,
        "ready": 51,
        "blocked": 31,
        "sisters": 9,
        "psychometrics": 82,
        "edges": r1["counts"]["edges"],
    }

    report = verify_rly_atlas_db(db1)
    assert report["ok"] is True
    assert report["findings"] == []


def test_freeze_triggers_block_writes_even_when_writable(tmp_path: Path) -> None:
    db_path = tmp_path / "rly_atlas.db"
    build_rly_atlas_db(db_path=db_path)
    os.chmod(db_path, stat.S_IWRITE | stat.S_IREAD)
    conn = sqlite3.connect(str(db_path))
    try:
        with pytest.raises(sqlite3.IntegrityError, match="frozen"):
            conn.execute("UPDATE rly_character SET name = 'Tampered' WHERE slug = 'aspen'")
        with pytest.raises(sqlite3.IntegrityError, match="frozen"):
            conn.execute("DELETE FROM rly_identity_lock WHERE slug = 'aspen'")
        with pytest.raises(sqlite3.IntegrityError, match="frozen"):
            conn.execute("UPDATE rly_psychometrics SET openness = 50 WHERE slug = 'aspen'")
        with pytest.raises(sqlite3.IntegrityError, match="frozen"):
            conn.execute("UPDATE atlas_meta SET frozen = 0 WHERE id = 1")
    finally:
        conn.close()


def test_readonly_uri_opens_and_views_work(tmp_path: Path) -> None:
    db_path = tmp_path / "rly_atlas.db"
    build_rly_atlas_db(db_path=db_path)
    conn = sqlite3.connect(_ro_uri(db_path), uri=True)
    try:
        for view in REQUIRED_VIEWS:
            rows = conn.execute(f"SELECT * FROM {view}").fetchall()
            assert rows, f"expected rows in {view}"
        asymmetric = conn.execute(
            "SELECT COUNT(*) FROM v_social_mutual WHERE reciprocal_kind IS NULL"
        ).fetchone()[0]
        assert asymmetric == 0
        aspen = conn.execute(
            "SELECT bust_size_class, recipe_host, lora_strength, clip_strength "
            "FROM rly_identity_lock WHERE slug = 'aspen'"
        ).fetchone()
        assert aspen == ("small", None, None, None)
        psych_count = conn.execute("SELECT COUNT(*) FROM rly_psychometrics").fetchone()[0]
        assert psych_count == 82
        macro_kinds = {
            row[0] for row in conn.execute("SELECT DISTINCT group_kind FROM v_psychometrics_macro").fetchall()
        }
        assert macro_kinds == {"roster", "sister", "social_style", "age_band"}
    finally:
        conn.close()


def test_sql_check_constraints_reject_contract_violations() -> None:
    ddl = DEFAULT_DDL_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.executescript(ddl)
        # Under-21 with authored desire must fail CHECK
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO rly_character (
                    slug, name, trigger, canon_status, review_status,
                    veil_bond_status, age_years, desire_status,
                    veil_target_status, repeatable_status,
                    profile_json, lived_json
                ) VALUES (
                    'young', 'Young', 'rlyyoung', 'extracted', 'unreviewed',
                    'unassigned', 20, 'authored',
                    'unset', 'unlocked', '{}', '{}'
                )
                """
            )
        # Unknown sister FK must fail
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO rly_character (
                    slug, name, trigger, canon_status, review_status,
                    sister_id, veil_bond_status, desire_status,
                    veil_target_status, repeatable_status,
                    profile_json, lived_json
                ) VALUES (
                    'bad_sis', 'Bad', 'rlybad', 'extracted', 'unreviewed',
                    'not_a_sister', 'assigned', 'unset',
                    'unset', 'unlocked', '{}', '{}'
                )
                """
            )
        # Self-edge in social graph must fail
        conn.execute(
            """
            INSERT INTO rly_character (
                slug, name, trigger, canon_status, review_status,
                veil_bond_status, desire_status,
                veil_target_status, repeatable_status,
                profile_json, lived_json
            ) VALUES (
                'solo', 'Solo', 'rlysolo', 'extracted', 'unreviewed',
                'unassigned', 'unset',
                'unset', 'unlocked', '{}', '{}'
            )
            """
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "INSERT INTO rly_social_edge (src_slug, dst_slug, kind) VALUES ('solo', 'solo', 'friend')"
            )
        # Psychometrics openness out of range (101) must fail CHECK
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO rly_psychometrics (
                    slug, profile_sha256, formula_version,
                    openness, conscientiousness, extraversion, agreeableness, neuroticism,
                    mbti_ei, mbti_sn, mbti_tf, mbti_jp,
                    circle_size, friend_count, acquaintance_count, ex_count,
                    desire_status, row_json
                ) VALUES (
                    'solo', '0000000000000000000000000000000000000000000000000000000000000000',
                    'rly.psychometrics.v2',
                    101, 50, 50, 50, 50,
                    50, 50, 50, 50,
                    0, 0, 0, 0,
                    'unset', '{}'
                )
                """
            )
    finally:
        conn.close()


def test_stale_json_fails_verify_and_audit_verify_db(tmp_path: Path) -> None:
    rly_copy = _copy_rly(tmp_path)
    db_path = tmp_path / "rly_atlas.db"
    build_rly_atlas_db(rly_dir=rly_copy, db_path=db_path)

    build_set_path = rly_copy / "build_set.json"
    data = json.loads(build_set_path.read_text(encoding="utf-8"))
    data["note"] = data["note"] + " (mutated)"
    build_set_path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    report = verify_rly_atlas_db(db_path, rly_dir=rly_copy)
    assert report["ok"] is False
    assert any("stale built_from_sha256" in msg for msg in report["findings"])
    assert audit_main(["--strict", "--verify-db", "--rly-dir", str(rly_copy), "--db", str(db_path)]) == 1


def test_build_refuses_dirty_atlas_and_cli_rebuild_overwrites_readonly(tmp_path: Path) -> None:
    rly_copy = _copy_rly(tmp_path)
    db_path = tmp_path / "rly_atlas.db"
    assert db_main(["build", "--rly-dir", str(rly_copy), "--db", str(db_path)]) == 0
    # Rebuild succeeds even though previous DB is marked OS read-only
    assert db_main(["build", "--rly-dir", str(rly_copy), "--db", str(db_path)]) == 0

    broken_path = rly_copy / "build_set.json"
    data = json.loads(broken_path.read_text(encoding="utf-8"))
    data["why"].pop("aspen")
    broken_path.write_text(json.dumps(data), encoding="utf-8")
    assert db_main(["build", "--rly-dir", str(rly_copy), "--db", str(tmp_path / "bad.db")]) == 1


def test_verify_catches_tampered_psychometrics_and_dropped_trigger(tmp_path: Path) -> None:
    db_path = tmp_path / "rly_atlas.db"
    build_rly_atlas_db(db_path=db_path)
    os.chmod(db_path, stat.S_IWRITE | stat.S_IREAD)
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("DROP TRIGGER trg_rly_psychometrics_freeze_upd")
        conn.execute(
            "UPDATE rly_psychometrics SET openness = 99, formula_version = 'evil.v0', row_json = '{\"tampered\":true}' WHERE slug = 'aspen'"
        )
        conn.commit()
    finally:
        conn.close()
    report = verify_rly_atlas_db(db_path)
    assert report["ok"] is False
    assert any("missing freeze trigger: trg_rly_psychometrics_freeze_upd" in f for f in report["findings"])
    assert any("formula_version mismatch" in f for f in report["findings"])
    assert any("openness mismatch" in f for f in report["findings"])
    assert any("row_json mismatch" in f for f in report["findings"])
