from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from PIL import Image
from PIL.PngImagePlugin import PngInfo

_PIPELINE = Path(__file__).resolve().parents[2]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.generation_run import SCHEMA  # noqa: E402
from comfyui_harness.output_recovery import (  # noqa: E402
    apply_recovered_outputs,
    discover_recoverable_outputs,
)


def _graph(prefix: str = "matrix/example/arm_s42") -> dict:
    return {
        "1": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "Pony/example.safetensors"}},
        "2": {"class_type": "CLIPTextEncode", "inputs": {"text": "positive"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": "negative"}},
        "4": {"class_type": "KSampler", "inputs": {"seed": 42}},
        "5": {"class_type": "SaveImage", "inputs": {"filename_prefix": prefix}},
    }


def _db(path: Path, output_root: Path, *, prefix: str = "matrix/example/arm_s42", status: str = "running", duplicate: int = 1) -> dict:
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    graph = _graph(prefix)
    ids = []
    for _ in range(duplicate):
        cur = conn.execute(
            """INSERT INTO generation_runs
               (run_name, positive_prompt, negative_prompt, seed, status, metadata)
               VALUES ('test','positive','negative',42,?,?)""",
            (
                status,
                json.dumps({
                    "matrix_id": "example",
                    "output_dir": str(output_root),
                    "checkpoint": "Pony/example.safetensors",
                    "graph": graph,
                    "spec": {"output_prefix": prefix},
                }),
            ),
        )
        ids.append(int(cur.lastrowid))
    conn.commit()
    conn.close()
    return {"ids": ids, "graph": graph, "prefix": prefix}


def _png(output_root: Path, prefix: str, graph: dict) -> Path:
    path = output_root.joinpath(*Path(prefix).parts).parent / (Path(prefix).name + "_00001_.png")
    path.parent.mkdir(parents=True, exist_ok=True)
    info = PngInfo()
    info.add_text("prompt", json.dumps(graph))
    Image.new("RGB", (2, 2), "black").save(path, pnginfo=info)
    return path


def _read_run(db: Path, run_id: int) -> sqlite3.Row:
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT status, output_path, completed_at, metadata FROM generation_runs WHERE id=?", (run_id,)).fetchone()
    conn.close()
    return row


def test_discovery_and_apply_attach_exact_png_without_claiming_completion(tmp_path):
    db = tmp_path / "miga.db"
    output_root = tmp_path / "out"
    record = _db(db, output_root)
    path = _png(output_root, record["prefix"], record["graph"])

    plan = discover_recoverable_outputs(db_path=db, output_dir=output_root)
    assert len(plan.candidates) == 1
    candidate = plan.candidates[0]
    assert candidate.run_id == record["ids"][0]
    assert candidate.output_path == path.relative_to(output_root).as_posix()

    result = apply_recovered_outputs(plan.candidates, db_path=db, output_dir=output_root)
    row = _read_run(db, candidate.run_id)
    metadata = json.loads(row["metadata"])
    assert result["applied_count"] == 1
    assert row["status"] == "running"
    assert row["output_path"] == candidate.output_path
    assert row["completed_at"] is None
    assert metadata["output_path_recovery"]["status_preserved"] == "running"


def test_discovery_skips_duplicate_miga_graphs_and_multiple_pngs(tmp_path):
    db = tmp_path / "miga.db"
    output_root = tmp_path / "out"
    record = _db(db, output_root, duplicate=2)
    _png(output_root, record["prefix"], record["graph"])

    plan = discover_recoverable_outputs(db_path=db, output_dir=output_root)
    assert not plan.candidates
    assert plan.skipped["multiple_miga_rows_match_graph_and_prefix"] == 2


def test_duplicate_graph_from_different_output_root_is_still_ambiguous(tmp_path):
    db = tmp_path / "miga.db"
    output_root = tmp_path / "out"
    record = _db(db, output_root)
    _png(output_root, record["prefix"], record["graph"])
    conn = sqlite3.connect(db)
    duplicate_metadata = {
        "output_dir": str(tmp_path / "other-out"),
        "graph": record["graph"],
        "spec": {"output_prefix": record["prefix"]},
    }
    conn.execute(
        """INSERT INTO generation_runs
           (run_name, positive_prompt, negative_prompt, seed, status, metadata)
           VALUES ('other-root','positive','negative',42,'completed',?)""",
        (json.dumps(duplicate_metadata),),
    )
    conn.commit()
    conn.close()

    plan = discover_recoverable_outputs(db_path=db, output_dir=output_root)
    assert not plan.candidates
    assert plan.skipped["multiple_miga_rows_match_graph_and_prefix"] == 1


def test_discovery_skips_multiple_exact_pngs_for_one_run(tmp_path):
    db = tmp_path / "miga.db"
    output_root = tmp_path / "out"
    record = _db(db, output_root)
    first = _png(output_root, record["prefix"], record["graph"])
    second = first.with_name(Path(record["prefix"]).name + "_00002_.png")
    second.write_bytes(first.read_bytes())

    plan = discover_recoverable_outputs(db_path=db, output_dir=output_root)
    assert not plan.candidates
    assert plan.skipped["multiple_exact_pngs"] == 1


def test_discovery_skips_png_graph_mismatch_and_nonterminally_ineligible_rows(tmp_path):
    db = tmp_path / "miga.db"
    output_root = tmp_path / "out"
    record = _db(db, output_root)
    wrong = _graph()
    wrong["4"]["inputs"]["seed"] = 43
    _png(output_root, record["prefix"], wrong)

    plan = discover_recoverable_outputs(db_path=db, output_dir=output_root)
    assert not plan.candidates
    assert plan.skipped["no_exact_png"] == 1

    terminal_db = tmp_path / "terminal.db"
    terminal = _db(terminal_db, output_root, status="completed")
    _png(output_root, terminal["prefix"], terminal["graph"])
    terminal_plan = discover_recoverable_outputs(db_path=terminal_db, output_dir=output_root)
    assert not terminal_plan.candidates


def test_apply_rechecks_state_before_writing(tmp_path):
    db = tmp_path / "miga.db"
    output_root = tmp_path / "out"
    record = _db(db, output_root)
    _png(output_root, record["prefix"], record["graph"])
    plan = discover_recoverable_outputs(db_path=db, output_dir=output_root)

    conn = sqlite3.connect(db)
    conn.execute("UPDATE generation_runs SET status='completed', completed_at='now' WHERE id=?", (record["ids"][0],))
    conn.commit()
    conn.close()

    result = apply_recovered_outputs(plan.candidates, db_path=db, output_dir=output_root)
    row = _read_run(db, record["ids"][0])
    assert result["applied_count"] == 0
    assert result["skipped"]["run_state_changed"] == 1
    assert row["status"] == "completed"
    assert row["output_path"] is None
