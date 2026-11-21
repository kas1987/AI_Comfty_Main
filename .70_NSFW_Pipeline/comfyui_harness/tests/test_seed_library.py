from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

_PIPELINE = Path(__file__).resolve().parents[2]
_SCRIPTS = _PIPELINE / "scripts"
for p in (_PIPELINE, _SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from comfyui_harness.seed_library import (  # noqa: E402
    categories_for_meta,
    connect,
    infer_categories,
    init_db,
    list_seeds,
    record_use,
    refresh_seed_stats,
    show_seed,
    sync_from_miga,
    tag_seed,
    untag_seed,
    upsert_seed,
)


def _miga_with_runs(path: Path, rows: list[tuple]) -> Path:
    """rows: (id, seed, session_name, started_at, metadata_dict)"""
    conn = sqlite3.connect(str(path))
    conn.execute(
        """CREATE TABLE generation_runs (
            id INTEGER PRIMARY KEY,
            seed INTEGER,
            session_name TEXT,
            started_at TEXT,
            metadata TEXT
        )"""
    )
    for rid, seed, session, started, meta in rows:
        conn.execute(
            "INSERT INTO generation_runs(id, seed, session_name, started_at, metadata) VALUES(?,?,?,?,?)",
            (rid, seed, session, started, json.dumps(meta)),
        )
    conn.commit()
    conn.close()
    return path


def test_multi_tag_and_untag(tmp_path: Path):
    db = tmp_path / "seed_library.db"
    init_db(db)
    conn = connect(db)
    try:
        tag_seed(conn, 918273, "base", source="curated", matrix_id="checkpoint_bare_prior")
        tag_seed(conn, 918273, "checkpoint_prior", source="curated", matrix_id="checkpoint_bare_prior")
        tag_seed(conn, 918273, "eth", source="curated")
        conn.commit()
        info = show_seed(conn, 918273)
        assert info is not None
        cats = {t["category_id"] for t in info["tags"]}
        assert cats == {"base", "checkpoint_prior", "eth"}
        n = untag_seed(conn, 918273, "eth")
        conn.commit()
        assert n == 1
        info2 = show_seed(conn, 918273)
        assert {t["category_id"] for t in info2["tags"]} == {"base", "checkpoint_prior"}
    finally:
        conn.close()


def test_record_use_dedupes_miga_run_id(tmp_path: Path):
    db = tmp_path / "seed_library.db"
    init_db(db)
    conn = connect(db)
    try:
        assert record_use(conn, seed=55, miga_run_id=100, category_id="base") is True
        assert record_use(conn, seed=55, miga_run_id=100, category_id="base") is False
        assert record_use(conn, seed=55, miga_run_id=101, category_id="type") is True
        refresh_seed_stats(conn, 55)
        conn.commit()
        info = show_seed(conn, 55)
        assert info["run_count"] == 2
        assert info["uses_by_category"]["base"] == 1
        assert info["uses_by_category"]["type"] == 1
    finally:
        conn.close()


def test_sync_from_miga_infers_and_counts(tmp_path: Path):
    db = tmp_path / "seed_library.db"
    miga = tmp_path / "miga.db"
    _miga_with_runs(
        miga,
        [
            (
                1,
                918273,
                "checkpoint_bare_prior_crp_v17_U01_upright_34",
                "2026-10-05T12:00:00Z",
                {"matrix_id": "checkpoint_bare_prior", "checkpoint": "Pony\\x.safetensors"},
            ),
            (
                2,
                918273,
                "checkpoint_bare_prior_pony_v23_U01_upright_34",
                "2026-10-05T12:01:00Z",
                {"matrix_id": "checkpoint_bare_prior", "seed_category": "base"},
            ),
            (
                3,
                440011,
                "eth_strip_focus_crp",
                "2026-10-05T12:02:00Z",
                {"matrix_id": "eth_strip_focus"},
            ),
        ],
    )
    init_db(db)
    conn = connect(db)
    try:
        result = sync_from_miga(conn, miga_path=miga)
        assert result["uses_added"] == 3
        assert result["seeds_touched"] == 2
        # second sync is idempotent
        result2 = sync_from_miga(conn, miga_path=miga)
        assert result2["uses_added"] == 0
        s918 = show_seed(conn, 918273)
        assert s918["run_count"] == 2
        assert "base" in {t["category_id"] for t in s918["tags"]}
        assert "checkpoint_prior" in {t["category_id"] for t in s918["tags"]}
        s440 = show_seed(conn, 440011)
        assert s440["run_count"] == 1
        assert "eth" in {t["category_id"] for t in s440["tags"]}
        listed = list_seeds(conn, category_id="base")
        assert any(r["value"] == 918273 for r in listed)
    finally:
        conn.close()


def test_infer_and_explicit_meta():
    assert "base" in infer_categories("checkpoint_bare_prior")
    assert "eth" in infer_categories("eth_strip_focus")
    assert categories_for_meta({"seed_category": "face"}) == ["face"]
    assert categories_for_meta(
        {"seed_categories": ["bust", "hang"]}, matrix_id="checkpoint_bare_prior"
    ) == ["bust", "hang"]


def test_curated_tag_survives_inferred_resync(tmp_path: Path):
    db = tmp_path / "seed_library.db"
    miga = tmp_path / "miga.db"
    _miga_with_runs(
        miga,
        [
            (
                9,
                172300,
                "checkpoint_bare_prior_x",
                "2026-10-05T12:00:00Z",
                {"matrix_id": "checkpoint_bare_prior"},
            ),
        ],
    )
    init_db(db)
    conn = connect(db)
    try:
        tag_seed(conn, 172300, "base", source="curated", note="keeper")
        conn.commit()
        sync_from_miga(conn, miga_path=miga)
        tags = show_seed(conn, 172300)["tags"]
        base = [t for t in tags if t["category_id"] == "base"]
        assert any(t["source"] == "curated" for t in base)
    finally:
        conn.close()


def test_upsert_note(tmp_path: Path):
    db = tmp_path / "seed_library.db"
    init_db(db)
    conn = connect(db)
    try:
        upsert_seed(conn, 1, note="a")
        upsert_seed(conn, 1, note="b")
        conn.commit()
        assert show_seed(conn, 1)["note"] == "b"
    finally:
        conn.close()
