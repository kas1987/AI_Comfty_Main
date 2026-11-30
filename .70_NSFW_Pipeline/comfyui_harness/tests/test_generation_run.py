from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from comfyui_harness.dispatcher import build_workflow as harness_build_workflow
from comfyui_harness.generation_run import (
    GenerationRun,
    GenerationRuns,
    QueueError,
    RunResult,
    build_graph,
)
from comfyui_harness.registry import WorkflowRecipe

GOLDEN = Path(__file__).parent / "golden" / "act_sweep_dap_6000.json"

LIVE_SCHEMA = """
CREATE TABLE generation_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_name TEXT, checkpoint_id INTEGER, lora_stack TEXT,
    workflow_id INTEGER, positive_prompt TEXT NOT NULL, negative_prompt TEXT NOT NULL DEFAULT '',
    seed INTEGER NOT NULL DEFAULT 0, cfg_scale REAL NOT NULL DEFAULT 7.0,
    steps INTEGER NOT NULL DEFAULT 25, sampler TEXT NOT NULL DEFAULT 'euler',
    started_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),
    completed_at TEXT, comfyui_prompt_id TEXT, output_path TEXT,
    status TEXT NOT NULL DEFAULT 'pending'
        CHECK(status IN ('pending','running','completed','failed')),
    session_name TEXT, metadata TEXT
)
"""


class FakeComfyClient:
    """In-memory adapter: records queued graphs and returns scripted results."""

    def __init__(self, db_path: Path | None = None):
        self.queued: list[dict] = []
        self.status_at_queue: list[str] = []
        self.reject = False
        self.result = RunResult(True, "act_sweep/dap_s6000_00001_.png")
        self.timeout = False
        self._db_path = db_path

    def queue(self, graph: dict) -> str:
        if self._db_path:
            conn = sqlite3.connect(str(self._db_path))
            self.status_at_queue.append(conn.execute("SELECT status FROM generation_runs").fetchone()[0])
            conn.close()
        if self.reject:
            raise QueueError("HTTP 400")
        self.queued.append(graph)
        return f"prompt-{len(self.queued)}"

    def wait(self, prompt_id: str) -> RunResult:
        if self.timeout:
            raise TimeoutError(f"{prompt_id} did not complete")
        return self.result


def _run(**overrides) -> GenerationRun:
    base = dict(
        run_name="dap_s6000",
        checkpoint_path="ckpt.safetensors",
        positive_prompt="pos",
        negative_prompt="neg",
        seed=6000,
        steps=10,
        cfg=5.5,
        sampler="euler_ancestral",
        scheduler="normal",
        width=832,
        height=1216,
        output_prefix="act_sweep/dap_s6000",
        loras=[{"name": "a.safetensors", "weight_model": 0.5, "weight_clip": 0.4}],
        session_name="s1",
        metadata={"act": "dap"},
    )
    base.update(overrides)
    return GenerationRun(**base)


def _row(db_path: Path) -> sqlite3.Row:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT * FROM generation_runs").fetchone()
    conn.close()
    return row


# ── graph ────────────────────────────────────────────────────────────────────
def test_graph_matches_act_sweep_golden():
    golden = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert build_graph(GenerationRun(**golden["run"])) == golden["graph"]


def test_graph_matches_harness_build_workflow():
    recipe = WorkflowRecipe(
        checkpoint="ckpt.safetensors", checkpoint_path="ckpt.safetensors", checkpoint_family="PMP",
        family_label="Pony_PMP6", sampler="euler_ancestral", scheduler="normal", steps=10, cfg=5.5,
        width=832, height=1216, seed=6000, positive_prompt="pos", negative_prompt="neg",
        loras=[{"name": "a.safetensors", "strength_model": 0.5, "strength_clip": 0.4}],
    )
    expected = harness_build_workflow(recipe, 6000, output_prefix="act_sweep/dap_s6000")
    assert build_graph(_run()) == expected


def test_graph_chains_loras_into_clip_and_sampler():
    run = _run(loras=[
        {"name": "a", "weight_model": 1.0, "weight_clip": 1.0},
        {"name": "b", "weight_model": 0.3, "weight_clip": 0.2},
    ])
    g = build_graph(run)
    assert g["2"]["inputs"]["model"] == ["1", 0] and g["3"]["inputs"]["model"] == ["2", 0]
    assert g["4"]["inputs"]["clip"] == ["3", 1] and g["5"]["inputs"]["clip"] == ["3", 1]
    assert g["7"]["inputs"]["model"] == ["3", 0]
    assert g["3"]["inputs"]["strength_clip"] == 0.2


def test_graph_without_loras_wires_checkpoint_directly():
    g = build_graph(_run(loras=[]))
    assert g["2"]["inputs"]["clip"] == ["1", 1]
    assert g["5"]["inputs"]["model"] == ["1", 0]
    assert g["6"]["inputs"]["vae"] == ["1", 2]


def test_graph_clip_skip_inserts_set_last_layer():
    g = build_graph(_run(loras=[], clip_skip=-2))
    assert g["2"]["class_type"] == "CLIPSetLastLayer"
    assert g["2"]["inputs"]["stop_at_clip_layer"] == -2
    assert g["2"]["inputs"]["clip"] == ["1", 1]
    assert g["3"]["inputs"]["clip"] == ["2", 0]
    assert g["4"]["inputs"]["clip"] == ["2", 0]


# ── records ──────────────────────────────────────────────────────────────────
@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "miga.db"


def test_submit_then_wait_records_full_lifecycle(db_path):
    client = FakeComfyClient(db_path)
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        handle = runs.submit(_run())
        mid = _row(db_path)
        assert (mid["status"], mid["comfyui_prompt_id"]) == ("running", "prompt-1")
        result = runs.wait(handle)

    assert result.ok
    row = _row(db_path)
    assert row["status"] == "completed"
    assert row["output_path"] == "act_sweep/dap_s6000_00001_.png"
    assert row["completed_at"]
    assert (row["run_name"], row["seed"], row["cfg_scale"], row["steps"]) == ("dap_s6000", 6000, 5.5, 10)
    assert (row["positive_prompt"], row["negative_prompt"], row["session_name"]) == ("pos", "neg", "s1")
    assert json.loads(row["lora_stack"]) == [{"name": "a.safetensors", "weight_model": 0.5, "weight_clip": 0.4}]
    metadata = json.loads(row['metadata'])
    assert metadata['checkpoint'] == 'ckpt.safetensors' and metadata['act'] == 'dap'
    assert metadata['graph'] == build_graph(_run())
    assert metadata['spec']['scheduler'] == 'normal'
    assert metadata['output_paths'] == ['act_sweep/dap_s6000_00001_.png']
    assert metadata['run_token']


def test_submit_indexes_running_status_after_comfy_accepts(db_path, monkeypatch):
    indexed = []

    def record_index_status(run_id):
        indexed.append((run_id, _row(db_path)["status"]))

    monkeypatch.setattr("comfyui_harness.hub_indexes.index_run_safe", record_index_status)
    with GenerationRuns(FakeComfyClient(), db_path, record_miga=True) as runs:
        handle = runs.submit(_run())

    assert handle.prompt_id == "prompt-1"
    assert indexed == [(1, "pending"), (1, "running")]


def test_failed_terminal_status_is_reindexed(db_path, monkeypatch):
    indexed = []

    def record_index_status(run_id):
        indexed.append((run_id, _row(db_path)["status"]))

    monkeypatch.setattr("comfyui_harness.hub_indexes.index_run_safe", record_index_status)
    client = FakeComfyClient()
    client.result = RunResult(False, error="node execution failed")
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        runs.wait(runs.submit(_run()))

    assert indexed == [(1, "pending"), (1, "running"), (1, "failed")]


def test_pending_row_exists_before_queueing(db_path):
    client = FakeComfyClient(db_path)
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        runs.submit(_run())
    assert client.status_at_queue == ["pending"]


def test_queued_graph_is_the_built_graph(db_path):
    client = FakeComfyClient()
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        runs.submit(_run())
    assert client.queued == [build_graph(_run())]


def test_rejected_queue_marks_row_failed(db_path):
    client = FakeComfyClient()
    client.reject = True
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        handle = runs.submit(_run())
        result = runs.wait(handle)
    row = _row(db_path)
    assert handle.prompt_id is None
    assert not result.ok
    assert (row["status"], row["comfyui_prompt_id"], row["output_path"]) == ("failed", None, None)
    assert row["completed_at"]


def test_timeout_marks_row_failed(db_path):
    client = FakeComfyClient()
    client.timeout = True
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        result = runs.wait(runs.submit(_run()))
    assert not result.ok
    assert _row(db_path)["status"] == "failed"


def test_resume_after_async_queue_drain_persists_completion_and_output(db_path):
    client = FakeComfyClient()
    client.result = RunResult(
        True,
        "act_sweep/dap_s6000_00001_.png",
        output_paths=["act_sweep/dap_s6000_00001_.png"],
        completed_at="2026-10-05T22:41:46Z",
    )
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        handle = runs.submit(_run())
        assert _row(db_path)["status"] == "running"

        result = runs.resume(handle.run_id, wait=False)

    row = _row(db_path)
    assert result.ok
    assert row["status"] == "completed"
    assert row["output_path"] == "act_sweep/dap_s6000_00001_.png"
    assert row["completed_at"] == "2026-10-05T22:41:46Z"


def test_comfy_error_marks_row_failed(db_path):
    client = FakeComfyClient()
    client.result = RunResult(False, error="node error")
    with GenerationRuns(client, db_path, record_miga=True) as runs:
        result = runs.wait(runs.submit(_run()))
    assert result.error == "node error"
    row = _row(db_path)
    assert (row["status"], row["output_path"]) == ("failed", None)


def test_existing_live_schema_and_rows_are_untouched(db_path):
    conn = sqlite3.connect(str(db_path))
    conn.execute(LIVE_SCHEMA)
    conn.execute("INSERT INTO generation_runs (positive_prompt, status) VALUES ('old', 'completed')")
    conn.commit()
    conn.close()

    with GenerationRuns(FakeComfyClient(), db_path, record_miga=True) as runs:
        runs.submit(_run())
    with GenerationRuns(FakeComfyClient(), db_path, record_miga=True):
        pass

    conn = sqlite3.connect(str(db_path))
    prompts = [r[0] for r in conn.execute("SELECT positive_prompt FROM generation_runs ORDER BY id")]
    conn.close()
    assert prompts == ["old", "pos"]
