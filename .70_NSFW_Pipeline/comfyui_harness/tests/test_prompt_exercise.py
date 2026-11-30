from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from comfyui_harness.evidence_edge import (
    accept_edge,
    list_edges,
    propose_edge,
    reject_edge,
)
from comfyui_harness.generation_run import GenerationRun, GenerationRuns, SCHEMA
from comfyui_harness.prompt_exercise import (
    expand_runs,
    get_exercise,
    board_payload,
    new_exercise_id,
    recipe_for_axis_value,
    runs_for_exercise,
    save_exercise,
    PromptExercise,
)
from comfyui_harness.prompt_recipe import PromptRecipe


@pytest.fixture
def ex_db(tmp_path: Path) -> Path:
    return tmp_path / "exercises.db"


@pytest.fixture
def sample_ex() -> PromptExercise:
    recipe = PromptRecipe(
        quality="q",
        subject="s",
        act="baseline act",
        camera="c",
        negatives=["n"],
    )
    return PromptExercise(
        id=new_exercise_id("breast weight dial"),
        hypothesis="heavier tigol improves ptosis without hurting act clarity",
        locked_checkpoint="ckpt.safetensors",
        locked_loras=[{"name": "a.safetensors", "weight_model": 0.5, "weight_clip": 0.5}],
        locked_recipe_parts=recipe.parts_dict(),
        axis_name="act",
        axis_values=["light act", "heavy act"],
        seed=42042,
    )


def test_save_and_get_exercise(ex_db: Path, sample_ex: PromptExercise):
    save_exercise(sample_ex, db_path=ex_db)
    got = get_exercise(sample_ex.id, db_path=ex_db)
    assert got is not None
    assert got.hypothesis.startswith("heavier tigol")
    assert got.axis_values == ["light act", "heavy act"]
    assert got.session_name.startswith("exercise:")


def test_legacy_exercise_db_gets_additive_atlas_slug_column(tmp_path: Path, sample_ex: PromptExercise):
    db = tmp_path / "legacy_exercises.db"
    conn = sqlite3.connect(str(db))
    conn.execute("""CREATE TABLE prompt_exercises (
        id TEXT PRIMARY KEY, hypothesis TEXT NOT NULL, locked_checkpoint TEXT NOT NULL,
        locked_loras_json TEXT NOT NULL, locked_recipe_json TEXT NOT NULL,
        axis_name TEXT NOT NULL, axis_values_json TEXT NOT NULL, seed INTEGER NOT NULL,
        session_name TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'draft',
        created_at TEXT NOT NULL, notes TEXT NOT NULL DEFAULT '')""")
    conn.execute(
        "INSERT INTO prompt_exercises VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        ("existing", "old hypothesis", "ckpt", "[]", "{}", "act", "[]", 42,
         "old-session", "draft", "2026-01-01T00:00:00Z", "keep me"),
    )
    conn.commit()
    conn.close()

    sample_ex.atlas_slug = "sample_persona"
    save_exercise(sample_ex, db_path=db)

    got_old = get_exercise("existing", db_path=db)
    got_new = get_exercise(sample_ex.id, db_path=db)
    assert got_old is not None and got_old.notes == "keep me" and got_old.atlas_slug == ""
    assert got_new is not None and got_new.atlas_slug == "sample_persona"


def test_expand_runs_tags_exercise_and_screening(sample_ex: PromptExercise):
    runs = expand_runs(sample_ex)
    assert len(runs) == 2
    assert runs[0].seed == 42042
    assert runs[0].metadata["exercise_id"] == sample_ex.id
    assert runs[0].metadata["seed_role"] == "screening"
    assert runs[0].metadata["axis_value"] == "light act"
    assert "heavy act" in runs[1].positive_prompt
    assert runs[0].output_prefix.startswith(f"exercises/{sample_ex.id}/")


def test_expanded_runs_keep_selected_atlas_slug(sample_ex: PromptExercise):
    sample_ex.atlas_slug = "sample_persona"
    assert all(r.metadata["atlas_slug"] == "sample_persona" for r in expand_runs(sample_ex))


def test_recipe_for_axis_value_only_changes_axis(sample_ex: PromptExercise):
    r = recipe_for_axis_value(sample_ex, "new act text")
    assert r.act == "new act text"
    assert r.subject == "s"
    assert r.quality == "q"


def test_runs_for_exercise_reads_miga(tmp_path: Path, sample_ex: PromptExercise):
    miga = tmp_path / "miga.db"
    runs = expand_runs(sample_ex)
    outputs = [f"{r.output_prefix}_00001_.png" for r in runs]

    class Fake:
        def __init__(self):
            self.i = 0

        def queue(self, graph):
            return f"p{self.i}"

        def wait(self, pid):
            from comfyui_harness.generation_run import RunResult

            path = outputs[self.i]
            self.i += 1
            return RunResult(True, path)

    client = Fake()
    with GenerationRuns(client, miga, record_miga=True) as gr:
        for run in runs:
            gr.wait(gr.submit(run))
    found = runs_for_exercise(sample_ex.id, miga_db=miga)
    assert len(found) == 2
    assert {f["axis_value"] for f in found} == {"light act", "heavy act"}


def test_edge_lifecycle(ex_db: Path, sample_ex: PromptExercise):
    save_exercise(sample_ex, db_path=ex_db)
    edge = propose_edge(
        exercise_id=sample_ex.id,
        from_node="axis:act",
        to_node="trait:ptosis",
        direction="improves",
        delta=1.2,
        n=2,
        sources=["human"],
        db_path=ex_db,
    )
    assert edge.status == "proposed"
    assert list_edges(sample_ex.id, db_path=ex_db)[0].id == edge.id
    accepted = accept_edge(edge.id, db_path=ex_db)
    assert accepted.status == "accepted"
    rejected = reject_edge(
        propose_edge(
            exercise_id=sample_ex.id,
            from_node="axis:act",
            to_node="trait:hands",
            direction="hurts",
            n=2,
            db_path=ex_db,
        ).id,
        db_path=ex_db,
        notes="noise",
    )
    assert rejected.status == "rejected"


def test_board_payload(ex_db: Path, tmp_path: Path, sample_ex: PromptExercise):
    save_exercise(sample_ex, db_path=ex_db)
    miga = tmp_path / "miga.db"
    conn = sqlite3.connect(str(miga))
    conn.execute(SCHEMA)
    conn.execute(
        """INSERT INTO generation_runs
           (run_name, positive_prompt, negative_prompt, seed, status, output_path, metadata)
           VALUES ('r','p','n',42042,'completed','exercises/x/00_a_00001_.png',?)""",
        (json.dumps({"exercise_id": sample_ex.id, "axis_value": "light act", "axis_index": 0}),),
    )
    conn.commit()
    conn.close()
    propose_edge(
        exercise_id=sample_ex.id,
        from_node="axis:act",
        to_node="trait:ptosis",
        direction="improves",
        n=1,
        db_path=ex_db,
    )
    payload = board_payload(sample_ex.id, exercises_db=ex_db, miga_db=miga)
    assert payload["exercise"]["id"] == sample_ex.id
    assert payload["exercise"]["atlas_slug"] == ""
    assert len(payload["runs"]) == 1
    assert len(payload["edges"]) == 1
