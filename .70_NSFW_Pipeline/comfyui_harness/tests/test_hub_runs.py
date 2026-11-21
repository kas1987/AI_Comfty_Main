from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from comfyui_harness.generation_run import SCHEMA
from comfyui_harness.hub_runs import (
    MatrixSpec,
    compose_matrix_runs,
    list_runs,
    write_workflows,
)


def _seed_miga(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    conn.executescript(SCHEMA)
    meta = json.dumps(
        {
            "checkpoint": "ckpt.safetensors",
            "exercise_id": "ex1",
            "seed_role": "screening",
            "axis_value": "doggy",
        }
    )
    conn.execute(
        """INSERT INTO generation_runs
        (run_name, session_name, status, seed, output_path, positive_prompt, negative_prompt, metadata)
        VALUES ('r1','sess-a','completed',42042,'NSFW/a.png','pos','neg',?)""",
        (meta,),
    )
    conn.execute(
        """INSERT INTO generation_runs
        (run_name, session_name, status, seed, output_path, positive_prompt, negative_prompt, metadata)
        VALUES ('r2','sess-b','failed',99,NULL,'other','neg','{}')"""
    )
    conn.commit()
    conn.close()


def test_list_runs_filters(tmp_path: Path):
    db = tmp_path / "miga.db"
    _seed_miga(db)
    all_rows = list_runs(miga_db=db, limit=10)
    assert len(all_rows) == 2
    assert list_runs(miga_db=db, session="sess-a")[0]["run_name"] == "r1"
    assert list_runs(miga_db=db, status="failed")[0]["run_name"] == "r2"
    assert list_runs(miga_db=db, exercise_id="ex1")[0]["id"] == 1
    assert list_runs(miga_db=db, has_output=True)[0]["output_path"]
    assert list_runs(miga_db=db, q="doggy")[0]["axis_value"] == "doggy"


def test_list_runs_finds_matches_older_than_recent_candidate_window(tmp_path: Path):
    db = tmp_path / "miga.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA)
    conn.execute(
        """INSERT INTO generation_runs (run_name, session_name, status, seed,
           positive_prompt, metadata) VALUES ('old-match','old-session','completed',1,
           'target prompt', '{}')"""
    )
    conn.executemany(
        """INSERT INTO generation_runs (run_name, session_name, status, seed,
           positive_prompt, metadata) VALUES (?,?,'completed',?,?, '{}')""",
        [
            (f"new-{i}", f"session-{i}", i, "unrelated prompt")
            for i in range(205)
        ],
    )
    conn.commit()
    conn.close()

    found = list_runs(miga_db=db, q="target prompt", limit=1)
    assert [row["run_name"] for row in found] == ["old-match"]


def test_compose_screening_dry_workflows(tmp_path: Path):
    spec = MatrixSpec(
        checkpoint="ckpt.safetensors",
        recipe_parts={
            "quality": "q",
            "subject": "s",
            "act": "standing",
            "camera": "c",
            "negatives": ["n"],
        },
        session_name="test-sess",
        seed_mode="screening",
        seed=42042,
    )
    runs, eid = compose_matrix_runs(spec)
    assert eid is None
    assert len(runs) == 1
    assert runs[0].seed == 42042
    assert runs[0].metadata["seed_role"] == "screening"
    written = write_workflows(runs, tmp_path / "wf")
    assert len(written) == 1
    data = json.loads((tmp_path / "wf" / written[0]).read_text(encoding="utf-8"))
    assert "1" in data  # checkpoint node


def test_compose_grid_times_axis():
    spec = MatrixSpec(
        checkpoint="ckpt.safetensors",
        recipe_parts={"quality": "", "subject": "s", "act": "a", "camera": "", "negatives": []},
        seed_mode="grid",
        seed=1000,
        grid_count=2,
        grid_stride=10,
        axis_name="act",
        axis_values=["doggy", "cowgirl"],
        session_name="g",
    )
    runs, _ = compose_matrix_runs(spec)
    assert len(runs) == 4  # 2 seeds x 2 acts
    seeds = {r.seed for r in runs}
    assert seeds == {1000, 1010}


def test_atlas_context_pins_live_profile_aurora_and_checkpoint_per_run(tmp_path: Path, monkeypatch):
    import sys

    scripts = Path(__file__).resolve().parents[2] / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    import atlas_character_bridge

    atlas_root = tmp_path / "atlas"
    profile_dir = atlas_root / "sample_persona"
    profile_dir.mkdir(parents=True)
    (profile_dir / "CHARACTER_PROFILE.json").write_text(
        json.dumps({
            "physical": {
                "nationality": "Polish", "ethnicity": "White", "hair_color": "brown",
                "eye_color": "green", "cup_letter": "D",
            },
            "aurora": {"quadrant": "Q3", "tier": "balanced"},
        }),
        encoding="utf-8",
    )
    monkeypatch.setattr(atlas_character_bridge, "_DEFAULT_ATLAS", atlas_root)
    monkeypatch.setattr(atlas_character_bridge, "_warehouse_row", lambda _slug: None)

    spec = MatrixSpec(
        checkpoint="SDXL\\perfectionRealisticILXL_60.safetensors",
        recipe_parts={"quality": "", "subject": "", "act": "standing", "camera": "bedroom", "negatives": []},
        seed_mode="grid",
        seed=12,
        grid_count=2,
        atlas_slug="sample_persona",
    )
    runs, _ = compose_matrix_runs(spec)

    assert len(runs) == 2
    contexts = [run.metadata["atlas_context"] for run in runs]
    assert runs[0].metadata["atlas_slug"] == "sample_persona"
    assert contexts[0]["atlas"]["profile_sha256"] == contexts[1]["atlas"]["profile_sha256"]
    assert contexts[0]["checkpoint_taxonomy"]["adapter_id"] == "perfection_ilxl"
    assert contexts[0]["checkpoint_taxonomy"]["comfyui_model_file"]["exists"] is True
    assert "masterpiece, best quality" in runs[0].positive_prompt
    assert "polish woman" in runs[0].positive_prompt
    assert runs[0].metadata["atlas_context_snapshot"] == contexts[0]["snapshot_sha256"]


def test_atlas_context_is_returned_in_run_gallery(tmp_path: Path):
    db = tmp_path / "miga.db"
    context = {
        "snapshot_sha256": "hash-1",
        "captured_at_utc": "2026-10-05T00:00:00+00:00",
        "aurora": {"metrics": {"quadrant": "Q3", "tier": "balanced", "soft_size": "medium"}},
        "checkpoint_taxonomy": {"adapter_id": "perfection_ilxl"},
    }
    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA)
    conn.execute(
        "INSERT INTO generation_runs (run_name, positive_prompt, seed, metadata) VALUES (?,?,?,?)",
        ("atlas-run", "profile prompt", 12, json.dumps({"atlas_slug": "sample_persona", "atlas_context": context})),
    )
    conn.commit()
    conn.close()

    row = list_runs(miga_db=db)[0]
    assert row["atlas_slug"] == "sample_persona"
    assert row["atlas_context"]["aurora"]["quadrant"] == "Q3"
    assert row["atlas_context"]["checkpoint_adapter_id"] == "perfection_ilxl"
