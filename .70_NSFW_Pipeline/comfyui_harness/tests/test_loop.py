"""L2 integration tests for loop_controller.py — ComfyUI + Ollama fully mocked."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from comfyui_harness.loop_controller import LoopConfig, LoopController, LoopResult
from comfyui_harness.poller import PollResult
from comfyui_harness.scorer import ScoreResult

# ── Schema ────────────────────────────────────────────────────────────────────

_SCHEMA = """
CREATE TABLE generation_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_name TEXT, checkpoint_id INTEGER, lora_stack TEXT, workflow_id INTEGER,
    positive_prompt TEXT NOT NULL, negative_prompt TEXT NOT NULL DEFAULT '',
    seed INTEGER NOT NULL DEFAULT 0, cfg_scale REAL NOT NULL DEFAULT 7.0,
    steps INTEGER NOT NULL DEFAULT 25, sampler TEXT NOT NULL DEFAULT 'euler',
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    completed_at TEXT, comfyui_prompt_id TEXT, output_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','running','completed','failed')),
    session_name TEXT, metadata TEXT
);
CREATE TABLE run_scores (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES generation_runs(id),
    scorer TEXT NOT NULL CHECK(scorer IN ('ollama','user')),
    model_used TEXT, letter_grade TEXT NOT NULL, numeric_score REAL NOT NULL,
    dimensions TEXT, notes TEXT,
    scored_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE score_trajectories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_name TEXT NOT NULL, run_id INTEGER NOT NULL,
    iteration INTEGER NOT NULL, score REAL NOT NULL, grade TEXT NOT NULL,
    plateau_detected INTEGER NOT NULL DEFAULT 0,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
CREATE TABLE checkpoint_compliance (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    checkpoint_id INTEGER, prompt_pattern TEXT,
    failure_type TEXT NOT NULL CHECK(failure_type IN ('refuses','artifacts','drift','attractor')),
    severity TEXT NOT NULL CHECK(severity IN ('hard_fail','degraded','minor')),
    notes TEXT,
    recorded_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now'))
);
"""


@pytest.fixture
def tmp_db(tmp_path: Path):
    db_path = tmp_path / "test_loop.db"
    conn = sqlite3.connect(str(db_path))
    conn.executescript(_SCHEMA)
    conn.commit()
    conn.close()
    return db_path


def _make_db(db_path: Path):
    from comfyui_harness.db import MigaDB

    return MigaDB(path=db_path)


# ── Fake registry ─────────────────────────────────────────────────────────────


@dataclass
class _FakeRecipe:
    checkpoint: str = "PMP6.safetensors"
    checkpoint_path: str = ".01_Best\\PMP6.safetensors"
    checkpoint_family: str = "PMP"
    family_label: str = "Pony_PMP6"
    sampler: str = "euler_ancestral"
    scheduler: str = "normal"
    steps: int = 10
    cfg: float = 5.5
    width: int = 832
    height: int = 1216
    seed: int = 4000
    positive_prompt: str = "score_9, dark skin, anal sex"
    negative_prompt: str = "worst quality"
    loras: list = field(default_factory=list)


class _FakeRegistry:
    def get_recipe(self, ethnicity, act, family="Pony_PMP6"):
        return _FakeRecipe()

    def load(self):
        pass


def _good_score() -> ScoreResult:
    return ScoreResult(
        numeric_score=8.0,
        letter_grade="A",
        laplacian=200.0,
        dimensions={
            "anatomy": 8,
            "act_accuracy": 8,
            "skin_realism": 8,
            "lighting": 8,
            "consistency": 8,
        },
    )


def _poor_score() -> ScoreResult:
    return ScoreResult(
        numeric_score=4.0,
        letter_grade="C",
        laplacian=40.0,
        dimensions={
            "anatomy": 3,
            "act_accuracy": 3,
            "skin_realism": 5,
            "lighting": 5,
            "consistency": 5,
        },
    )


def _make_controller(tmp_db: Path, config: LoopConfig | None = None) -> LoopController:
    cfg = config or LoopConfig(ethnicity="american_black", act="anal", seeds=[4000, 4001])
    registry = _FakeRegistry()
    db = _make_db(tmp_db)
    return LoopController(cfg, registry, db, session_name="test_session")


def _poll_success(tmp_path: Path) -> PollResult:
    png = tmp_path / "output.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n")  # minimal PNG header
    return PollResult(success=True, output_paths=[png], prompt_id="pid-1", elapsed_seconds=5.0)


# ── plateau_check unit tests ──────────────────────────────────────────────────


def test_plateau_check_false_insufficient_data(tmp_db: Path) -> None:
    ctrl = _make_controller(tmp_db)
    with _make_db(tmp_db):
        assert ctrl.plateau_check([]) is False
        assert ctrl.plateau_check([{"score": 7.0}]) is False


def test_plateau_check_true_when_stagnant(tmp_db: Path) -> None:
    ctrl = _make_controller(tmp_db)
    trajectories = [{"score": 7.0}, {"score": 7.1}]  # delta=0.1 < 0.5
    with _make_db(tmp_db):
        assert ctrl.plateau_check(trajectories) is True


def test_plateau_check_false_when_improving(tmp_db: Path) -> None:
    ctrl = _make_controller(tmp_db)
    trajectories = [{"score": 5.0}, {"score": 6.0}]  # delta=1.0 >= 0.5
    with _make_db(tmp_db):
        assert ctrl.plateau_check(trajectories) is False


# ── refinement_strategy unit tests ───────────────────────────────────────────


def test_refinement_poor_anatomy_increases_cfg(tmp_db: Path) -> None:
    ctrl = _make_controller(tmp_db)
    score = ScoreResult(8.0, "A", 200.0, {"anatomy": 3.0, "act_accuracy": 8.0})
    result = ctrl.refinement_strategy(score, iteration=0)
    assert result.get("cfg_delta", 0) > 0


def test_refinement_poor_act_accuracy_varies_seed(tmp_db: Path) -> None:
    ctrl = _make_controller(tmp_db)
    score = ScoreResult(8.0, "A", 200.0, {"anatomy": 8.0, "act_accuracy": 2.0})
    result = ctrl.refinement_strategy(score, iteration=0)
    assert result.get("seed_vary") is True


def test_refinement_iteration_3_varies_seed(tmp_db: Path) -> None:
    ctrl = _make_controller(tmp_db)
    score = ScoreResult(8.0, "A", 200.0, {"anatomy": 8.0, "act_accuracy": 8.0})
    result = ctrl.refinement_strategy(score, iteration=3)
    assert result.get("seed_vary") is True


def test_refinement_good_score_no_changes(tmp_db: Path) -> None:
    ctrl = _make_controller(tmp_db)
    score = ScoreResult(8.0, "A", 200.0, {"anatomy": 8.0, "act_accuracy": 8.0})
    result = ctrl.refinement_strategy(score, iteration=0)
    assert result.get("cfg_delta", 0) == 0
    assert not result.get("seed_vary")


# ── full loop integration tests ───────────────────────────────────────────────


def test_full_loop_target_reached(tmp_db: Path, tmp_path: Path) -> None:
    """Loop stops at first iteration when score >= target."""
    poll_res = _poll_success(tmp_path)
    good = _good_score()  # 8.0 >= 7.5 (A threshold)

    with (
        patch("comfyui_harness.loop_controller.dispatch", return_value="pid-1"),
        patch("comfyui_harness.loop_controller.poll", return_value=poll_res),
        patch("comfyui_harness.loop_controller.score_output", return_value=good),
    ):
        ctrl = _make_controller(tmp_db)
        with _make_db(tmp_db) as db:
            ctrl.db = db
            result = ctrl.run()

    assert result.stopped_reason == "target_reached"
    assert result.best_score == 8.0
    assert result.best_grade == "A"
    assert result.iterations == 1


def test_full_loop_plateau_stops_loop(tmp_db: Path, tmp_path: Path) -> None:
    """Loop stops after plateau_window stagnant scores."""
    poll_res = _poll_success(tmp_path)
    stagnant = ScoreResult(
        5.0,
        "C",
        100.0,
        {"anatomy": 5, "act_accuracy": 5, "skin_realism": 5, "lighting": 5, "consistency": 5},
    )

    cfg = LoopConfig(
        ethnicity="american_black",
        act="anal",
        seeds=[4000, 4001, 4002, 4003, 4004],
        max_iterations=10,
        plateau_delta=0.5,
        plateau_window=2,
        target_grade="A",
    )

    with (
        patch("comfyui_harness.loop_controller.dispatch", return_value="pid-1"),
        patch("comfyui_harness.loop_controller.poll", return_value=poll_res),
        patch("comfyui_harness.loop_controller.score_output", return_value=stagnant),
    ):
        ctrl = _make_controller(tmp_db, cfg)
        with _make_db(tmp_db) as db:
            ctrl.db = db
            result = ctrl.run()

    assert result.stopped_reason == "plateau"
    assert result.iterations == 2  # plateau detected after window=2 stagnant scores


def test_full_loop_max_iterations_respected(tmp_db: Path, tmp_path: Path) -> None:
    poll_res = _poll_success(tmp_path)
    improving = [
        ScoreResult(
            3.0 + i * 0.6,
            "D",
            100.0,
            {"anatomy": 5, "act_accuracy": 5, "skin_realism": 5, "lighting": 5, "consistency": 5},
        )
        for i in range(10)
    ]

    cfg = LoopConfig(
        ethnicity="american_black",
        act="anal",
        seeds=list(range(4000, 4010)),
        max_iterations=3,
        target_grade="S",
    )

    call_idx = {"n": 0}

    def _score_side(*args, **kwargs):
        idx = min(call_idx["n"], len(improving) - 1)
        call_idx["n"] += 1
        return improving[idx]

    with (
        patch("comfyui_harness.loop_controller.dispatch", return_value="pid-1"),
        patch("comfyui_harness.loop_controller.poll", return_value=poll_res),
        patch("comfyui_harness.loop_controller.score_output", side_effect=_score_side),
    ):
        ctrl = _make_controller(tmp_db, cfg)
        with _make_db(tmp_db) as db:
            ctrl.db = db
            result = ctrl.run()

    assert result.stopped_reason == "max_iterations"
    assert result.iterations == 3


def test_full_loop_hard_fail_stops(tmp_db: Path, tmp_path: Path) -> None:
    """Hard fail from consistency check stops the loop immediately."""
    poll_res = _poll_success(tmp_path)
    score = ScoreResult(
        1.0,
        "F",
        50.0,
        {"anatomy": 8, "act_accuracy": 1.0, "skin_realism": 5, "lighting": 5, "consistency": 5},
    )

    # Pre-insert a hard_fail to trigger check_output blocking
    conn = sqlite3.connect(str(tmp_db))
    conn.execute(
        "INSERT INTO checkpoint_compliance (prompt_pattern, failure_type, severity) "
        "VALUES ('test', 'refuses', 'hard_fail')"
    )
    conn.commit()
    conn.close()

    with (
        patch("comfyui_harness.loop_controller.dispatch", return_value="pid-1"),
        patch("comfyui_harness.loop_controller.poll", return_value=poll_res),
        patch("comfyui_harness.loop_controller.score_output", return_value=score),
    ):
        ctrl = _make_controller(tmp_db)
        with _make_db(tmp_db) as db:
            ctrl.db = db
            result = ctrl.run()

    assert result.stopped_reason == "hard_fail"


def test_loop_writes_trajectories_to_db(tmp_db: Path, tmp_path: Path) -> None:
    poll_res = _poll_success(tmp_path)
    scores = [
        ScoreResult(
            5.0,
            "C",
            100.0,
            {"anatomy": 5, "act_accuracy": 5, "skin_realism": 5, "lighting": 5, "consistency": 5},
        ),
        ScoreResult(
            6.0,
            "B",
            150.0,
            {"anatomy": 6, "act_accuracy": 6, "skin_realism": 6, "lighting": 6, "consistency": 6},
        ),
        ScoreResult(
            7.6,
            "A",
            200.0,
            {"anatomy": 8, "act_accuracy": 8, "skin_realism": 8, "lighting": 8, "consistency": 8},
        ),
    ]
    call_idx = {"n": 0}

    def _score_side(*args, **kwargs):
        idx = min(call_idx["n"], len(scores) - 1)
        call_idx["n"] += 1
        return scores[idx]

    cfg = LoopConfig(
        ethnicity="american_black",
        act="anal",
        seeds=[4000, 4001, 4002],
        max_iterations=5,
        target_grade="A",
    )

    with (
        patch("comfyui_harness.loop_controller.dispatch", return_value="pid-1"),
        patch("comfyui_harness.loop_controller.poll", return_value=poll_res),
        patch("comfyui_harness.loop_controller.score_output", side_effect=_score_side),
    ):
        ctrl = _make_controller(tmp_db, cfg)
        with _make_db(tmp_db) as db:
            ctrl.db = db
            result = ctrl.run()

    conn = sqlite3.connect(str(tmp_db))
    rows = conn.execute(
        "SELECT * FROM score_trajectories WHERE session_name='test_session'"
    ).fetchall()
    conn.close()

    assert len(rows) == 3  # one per iteration until target reached
    assert result.stopped_reason == "target_reached"
