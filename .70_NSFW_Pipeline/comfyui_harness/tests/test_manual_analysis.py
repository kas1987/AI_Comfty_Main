from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from comfyui_harness.generation_run import SCHEMA
from comfyui_harness.manual_analysis import export_exercise_pack, new_manual_pack, run_paths


def test_export_exercise_pack(tmp_path: Path):
    db = tmp_path / "miga.db"
    out = tmp_path / "out"
    ex_dir = out / "exercises" / "ex-test"
    ex_dir.mkdir(parents=True)
    wf = {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "x.safetensors"}},
    }
    (ex_dir / "run_a.workflow.json").write_text(json.dumps(wf), encoding="utf-8")

    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA)
    meta = {
        "exercise_id": "ex-test",
        "axis_name": "subject",
        "axis_value": "scandinavian woman, swedish",
        "axis_index": 0,
        "checkpoint": "Pony\\x.safetensors",
        "scheduler": "karras",
        "width": 832,
        "height": 1216,
        "prompt_parts": {
            "quality": "q",
            "subject": "scandinavian woman",
            "act": "kneeling",
            "camera": "beach",
            "negatives": ["bad"],
            "extras": {},
        },
    }
    conn.execute(
        """INSERT INTO generation_runs
        (run_name, session_name, status, seed, output_path, positive_prompt, negative_prompt,
         steps, cfg_scale, sampler, metadata)
        VALUES ('run_a','sess','completed',42100,'exercises/ex-test/a.png','pos','neg',
                30,6.0,'dpmpp_2m',?)""",
        (json.dumps(meta),),
    )
    conn.commit()
    conn.close()

    # Point pack root at tmp via monkeypatch of PACKS_ROOT
    import comfyui_harness.manual_analysis as ma

    ma.PACKS_ROOT = tmp_path / "packs"
    ma.MANUAL_ROOT = tmp_path
    ma.RUNLOG_PATH = tmp_path / "RUNLOG.md"
    ma.WORKFLOWS_ROOT = tmp_path / "workflows"

    result = export_exercise_pack(
        "ex-test",
        pack_id="pack-one",
        miga_db=db,
        out_root=out,
        char_keys=["nordic_blonde"],
    )
    dest = Path(result["path"])
    assert (dest / "CARD.json").is_file()
    assert (dest / "RECIPE.json").is_file()
    assert (dest / "api" / "01_nordic-blonde.api.json").is_file()
    card = json.loads((dest / "CARD.json").read_text(encoding="utf-8"))
    assert card["linked_exercise_id"] == "ex-test"
    assert card["linked_run_ids"] == [1]


def test_new_blank_manual_pack(tmp_path: Path):
    import comfyui_harness.manual_analysis as ma

    ma.PACKS_ROOT = tmp_path / "packs"
    ma.MANUAL_ROOT = tmp_path
    ma.RUNLOG_PATH = tmp_path / "RUNLOG.md"
    ma.WORKFLOWS_ROOT = tmp_path / "workflows"
    out = new_manual_pack(pack_id="blank-1", hypothesis="h", tier="standard")
    assert Path(out["path"], "CARD.json").is_file()


def test_run_paths_resolves_archived_output_and_rejects_escape(tmp_path: Path):
    db = tmp_path / "miga.db"
    live = tmp_path / "live"
    archive = tmp_path / "archive"
    archived_image = archive / "exercises" / "ex-old" / "run-old.png"
    archived_image.parent.mkdir(parents=True)
    archived_image.write_bytes(b"png")
    live.mkdir()

    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA)
    conn.execute(
        """INSERT INTO generation_runs (run_name, positive_prompt, output_path, metadata)
           VALUES ('run-old','pos','exercises/ex-old/run-old.png',?)""",
        (json.dumps({"exercise_id": "ex-old"}),),
    )
    conn.execute(
        """INSERT INTO generation_runs (run_name, positive_prompt, output_path, metadata)
           VALUES ('run-escape','pos','../outside.png','{}')"""
    )
    conn.commit()
    conn.close()

    archived = run_paths(1, miga_db=db, live_root=live, archive_root=archive)
    escaped = run_paths(2, miga_db=db, live_root=live, archive_root=archive)
    assert archived["output_abs"] == str(archived_image.resolve())
    assert archived["media_url"] == "/media/exercises/ex-old/run-old.png"
    assert archived["exercise_dir"] is None
    assert escaped["output_abs"] is None
    assert escaped["media_url"] is None
