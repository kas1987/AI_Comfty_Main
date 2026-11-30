from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

from comfyui_harness.generation_run import GenerationRun, GenerationRuns, build_graph
from comfyui_harness.seed_policy import Seed, golden, grid, screening

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


class _FakeClient:
    def queue(self, graph: dict) -> str:
        return "pid-1"

    def wait(self, prompt_id: str):
        from comfyui_harness.generation_run import RunResult

        return RunResult(True, "out.png")


def test_screening_and_golden_roles():
    assert screening(42042) == Seed(42042, "screening")
    assert golden(7) == Seed(7, "golden")


def test_grid_arithmetic():
    assert grid(58000, 0).value == 58000
    assert grid(58000, 3).value == 58300
    assert grid(57000, 2, stride=10) == Seed(57020, "grid")


def test_golden_does_not_touch_mastery_db(tmp_path: Path):
    mastery = tmp_path / "mastery.db"
    assert not mastery.exists()
    g = golden(99)
    assert g.role == "golden"
    assert not mastery.exists()


def test_act_sweep_tags_screening_role():
    import act_sweep as a

    run = a.make_run("dap", 6000)
    assert run.seed == 6000
    assert run.metadata["seed_role"] == "screening"


def test_ethnicity_sweep_tags_screening_role():
    import ethnicity_sweep as e

    run = e.make_run("nordic_blonde", "dap", 4000)
    assert run.seed == 4000
    assert run.metadata["seed_role"] == "screening"


def test_seed_role_persisted_on_submit(tmp_path: Path):
    import act_sweep as a

    run = a.make_run("dap", 6000, session_name="s")
    db = tmp_path / "miga.db"
    with GenerationRuns(_FakeClient(), db, record_miga=True) as runs:
        runs.submit(run)
    conn = sqlite3.connect(str(db))
    meta = json.loads(conn.execute("SELECT metadata FROM generation_runs").fetchone()[0])
    conn.close()
    assert meta["seed_role"] == "screening"
    assert meta["act"] == "dap"


def test_seed_does_not_change_graph():
    import json
    import act_sweep as a

    golden_graph = json.loads(
        (Path(__file__).parent / "golden" / "act_sweep_dap_6000.json").read_text(
            encoding="utf-8"
        )
    )["graph"]
    assert build_graph(a.make_run("dap", 6000)) == golden_graph
