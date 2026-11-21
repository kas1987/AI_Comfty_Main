from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from comfyui_harness.generation_run import SCHEMA
from comfyui_harness.matrix_facets import build_facet_index, infer_family, project_run


def test_infer_family():
    assert infer_family(r"SDXL\ponyRealism_V23.safetensors") == "Pony"
    assert infer_family("cyberrealisticXL_v90.safetensors") == "SDXL"


def test_project_act_from_path():
    row = {
        "id": 1,
        "run_name": "facial_s6000",
        "session_name": "act_sweep",
        "status": "completed",
        "seed": 6000,
        "output_path": "act_sweep/facial_s6000_00001_.png",
        "positive_prompt": "1girl",
        "negative_prompt": "",
        "metadata": json.dumps({"checkpoint": "ponyRealism_V23.safetensors"}),
    }
    p = project_run(row)
    assert p["family"] == "Pony"
    assert p["facets"]["act"] == "facial"
    assert p["facets"]["session"] == "act_sweep"


def test_build_index(tmp_path: Path):
    db = tmp_path / "miga.db"
    conn = sqlite3.connect(str(db))
    conn.executescript(SCHEMA)
    conn.execute(
        """INSERT INTO generation_runs
        (run_name, session_name, status, seed, output_path, positive_prompt, negative_prompt, metadata)
        VALUES ('r','act_sweep','completed',1,'act_sweep/doggy_x.png','pos','neg',?)""",
        (json.dumps({"checkpoint": "ponyRealism_V23.safetensors"}),),
    )
    conn.commit()
    conn.close()
    cache = tmp_path / "idx.json"
    idx = build_facet_index(miga_db=db, write_cache=True, cache_path=cache)
    assert idx["total_runs"] == 1
    assert "Pony" in idx["families"]
    assert any(c["value"] == "doggy" for c in idx["grids"]["act"])
    assert cache.is_file()
