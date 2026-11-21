"""Prompt Exercise: one hypothesis, one axis, everything else locked."""
from __future__ import annotations

import json
import re
import sqlite3
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from comfyui_harness.db import MIGA_DB
from comfyui_harness.generation_run import GenerationRun
from comfyui_harness.paths import MATRIX_SEEDS_OUT
from comfyui_harness.prompt_recipe import PromptRecipe
from comfyui_harness.run_record import iter_runs
from comfyui_harness.seed_policy import screening

try:
    from db_paths import EXERCISES_DB
except ImportError:
    EXERCISES_DB = Path(__file__).resolve().parents[1] / "db" / "exercises.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS prompt_exercises (
    id TEXT PRIMARY KEY,
    hypothesis TEXT NOT NULL,
    locked_checkpoint TEXT NOT NULL,
    locked_loras_json TEXT NOT NULL,
    locked_recipe_json TEXT NOT NULL,
    axis_name TEXT NOT NULL,
    axis_values_json TEXT NOT NULL,
    seed INTEGER NOT NULL,
    session_name TEXT NOT NULL,
    atlas_slug TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK(status IN ('draft','running','scored','closed')),
    created_at TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS evidence_edges (
    id TEXT PRIMARY KEY,
    exercise_id TEXT NOT NULL REFERENCES prompt_exercises(id),
    from_node TEXT NOT NULL,
    to_node TEXT NOT NULL,
    direction TEXT NOT NULL
        CHECK(direction IN ('improves','hurts','flat','mixed')),
    delta REAL,
    n INTEGER NOT NULL DEFAULT 0,
    sources_json TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'proposed'
        CHECK(status IN ('proposed','accepted','rejected','needs_more_n')),
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
"""

RECIPE_AXES = frozenset({"quality", "subject", "act", "camera"})


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _slug(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return (s[:40] or "exercise")


@dataclass
class PromptExercise:
    """One claim under test: locked recipe/checkpoint/loras/seed, one varying axis."""

    id: str
    hypothesis: str
    locked_checkpoint: str
    locked_loras: list[dict] = field(default_factory=list)
    locked_recipe_parts: dict = field(default_factory=dict)
    axis_name: str = "act"
    axis_values: list[str] = field(default_factory=list)
    seed: int = 42042
    session_name: str = ""
    status: str = "draft"
    notes: str = ""
    atlas_slug: str = ""
    created_at: str = ""

    @property
    def output_prefix_root(self) -> str:
        return f"exercises/{self.id}"


def new_exercise_id(hypothesis: str) -> str:
    return f"{_slug(hypothesis)}-{uuid.uuid4().hex[:8]}"


def open_db(path: Path | None = None) -> sqlite3.Connection:
    p = path or EXERCISES_DB
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(p))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.executescript(SCHEMA)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(prompt_exercises)")}
    if "atlas_slug" not in columns:
        conn.execute("ALTER TABLE prompt_exercises ADD COLUMN atlas_slug TEXT NOT NULL DEFAULT ''")
    conn.commit()
    return conn


def save_exercise(ex: PromptExercise, db_path: Path | None = None) -> PromptExercise:
    if not ex.created_at:
        ex.created_at = _utc_now()
    if not ex.session_name:
        ex.session_name = f"exercise:{ex.id}"
    conn = open_db(db_path)
    conn.execute(
        """INSERT OR REPLACE INTO prompt_exercises
           (id, hypothesis, locked_checkpoint, locked_loras_json, locked_recipe_json,
            axis_name, axis_values_json, seed, session_name, status, created_at, notes, atlas_slug)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (
            ex.id,
            ex.hypothesis,
            ex.locked_checkpoint,
            json.dumps(ex.locked_loras),
            json.dumps(ex.locked_recipe_parts),
            ex.axis_name,
            json.dumps(ex.axis_values),
            ex.seed,
            ex.session_name,
            ex.status,
            ex.created_at,
            ex.notes,
            ex.atlas_slug,
        ),
    )
    conn.commit()
    conn.close()
    return ex


def get_exercise(exercise_id: str, db_path: Path | None = None) -> PromptExercise | None:
    conn = open_db(db_path)
    row = conn.execute(
        "SELECT * FROM prompt_exercises WHERE id=?", (exercise_id,)
    ).fetchone()
    conn.close()
    if not row:
        return None
    return _row_to_exercise(row)


def list_exercises(db_path: Path | None = None, status: str | None = None) -> list[PromptExercise]:
    conn = open_db(db_path)
    if status:
        rows = conn.execute(
            "SELECT * FROM prompt_exercises WHERE status=? ORDER BY created_at DESC",
            (status,),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM prompt_exercises ORDER BY created_at DESC"
        ).fetchall()
    conn.close()
    return [_row_to_exercise(r) for r in rows]


def set_status(exercise_id: str, status: str, db_path: Path | None = None) -> None:
    conn = open_db(db_path)
    conn.execute(
        "UPDATE prompt_exercises SET status=? WHERE id=?", (status, exercise_id)
    )
    conn.commit()
    conn.close()


def _row_to_exercise(row: sqlite3.Row) -> PromptExercise:
    return PromptExercise(
        id=row["id"],
        hypothesis=row["hypothesis"],
        locked_checkpoint=row["locked_checkpoint"],
        locked_loras=json.loads(row["locked_loras_json"] or "[]"),
        locked_recipe_parts=json.loads(row["locked_recipe_json"] or "{}"),
        axis_name=row["axis_name"],
        axis_values=json.loads(row["axis_values_json"] or "[]"),
        seed=int(row["seed"]),
        session_name=row["session_name"] or "",
        status=row["status"],
        notes=row["notes"] or "",
        atlas_slug=row["atlas_slug"] or "",
        created_at=row["created_at"] or "",
    )


def recipe_for_axis_value(ex: PromptExercise, value: str) -> PromptRecipe:
    """Locked recipe with the single axis slot replaced by value."""
    parts = dict(ex.locked_recipe_parts)
    axis = ex.axis_name
    if axis in RECIPE_AXES:
        parts[axis] = value
    elif axis == "negatives" or axis.startswith("negative"):
        parts["negatives"] = [value]
    elif axis.startswith("extra:"):
        extras = dict(parts.get("extras") or {})
        extras[axis.split(":", 1)[1]] = value
        parts["extras"] = extras
    else:
        raise ValueError(f"unsupported axis_name: {axis!r}")
    return PromptRecipe(
        quality=parts.get("quality") or "",
        subject=parts.get("subject") or "",
        act=parts.get("act") or "",
        camera=parts.get("camera") or "",
        negatives=list(parts.get("negatives") or []),
        extras=dict(parts.get("extras") or {}),
    )


def expand_runs(
    ex: PromptExercise,
    *,
    steps: int = 10,
    cfg: float = 5.5,
    sampler: str = "euler_ancestral",
    scheduler: str = "normal",
    width: int = 832,
    height: int = 1216,
) -> list[GenerationRun]:
    """One Generation Run per axis value; screening seed; exercise_id in metadata."""
    seed_obj = screening(ex.seed)
    runs: list[GenerationRun] = []
    for i, value in enumerate(ex.axis_values):
        recipe = recipe_for_axis_value(ex, value)
        positive, negative = recipe.render()
        label = f"{i:02d}_{_slug(value)[:24]}"
        runs.append(
            GenerationRun(
                run_name=f"{ex.id}_{label}",
                checkpoint_path=ex.locked_checkpoint,
                positive_prompt=positive,
                negative_prompt=negative,
                seed=seed_obj.value,
                steps=steps,
                cfg=cfg,
                sampler=sampler,
                scheduler=scheduler,
                width=width,
                height=height,
                output_prefix=f"{ex.output_prefix_root}/{label}",
                loras=list(ex.locked_loras),
                session_name=ex.session_name,
                metadata={
                    "exercise_id": ex.id,
                    "axis_name": ex.axis_name,
                    "axis_value": value,
                    "axis_index": i,
                    "prompt_parts": recipe.parts_dict(),
                    "seed_role": seed_obj.role,
                    "hypothesis": ex.hypothesis,
                    "atlas_slug": ex.atlas_slug,
                },
            )
        )
    return runs


def runs_for_exercise(
    exercise_id: str,
    miga_db: Path | None = None,
) -> list[dict[str, Any]]:
    """Load Generation Run rows from miga.db tagged with this exercise_id."""
    return [
        {
            "id": run["id"],
            "run_name": run["run_name"],
            "status": run["status"],
            "seed": run["seed"],
            "output_path": run["output_path"],
            "positive_prompt": run["positive_prompt"],
            "axis_value": run["metadata"].get("axis_value"),
            "axis_index": run["metadata"].get("axis_index"),
            "metadata": run["metadata"],
        }
        for run in iter_runs(miga_db or MIGA_DB, exercise_id=exercise_id)
    ]


def board_payload(
    exercise_id: str,
    *,
    exercises_db: Path | None = None,
    miga_db: Path | None = None,
) -> dict[str, Any]:
    """JSON for the exercise board viewer."""
    from comfyui_harness.evidence_edge import list_edges

    ex = get_exercise(exercise_id, db_path=exercises_db)
    if ex is None:
        raise KeyError(exercise_id)
    runs = runs_for_exercise(exercise_id, miga_db=miga_db)
    edges = [e.to_dict() for e in list_edges(exercise_id, db_path=exercises_db)]
    return {
        "exercise": {
            "id": ex.id,
            "hypothesis": ex.hypothesis,
            "axis_name": ex.axis_name,
            "axis_values": ex.axis_values,
            "seed": ex.seed,
            "status": ex.status,
            "session_name": ex.session_name,
            "locked_checkpoint": ex.locked_checkpoint,
            "output_prefix_root": ex.output_prefix_root,
            "notes": ex.notes,
            "atlas_slug": ex.atlas_slug,
        },
        "runs": runs,
        "edges": edges,
        "output_root": MATRIX_SEEDS_OUT.as_posix(),
    }
