from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from comfyui_harness.generation_run import GenerationRun, GenerationRuns
from comfyui_harness.run_record import (
    get_run,
    get_run_by_output,
    iter_runs,
    record_for_insight,
    recover_from_png,
)

_SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


class _FakeClient:
    def queue(self, graph: dict) -> str:
        return "pid-9"

    def wait(self, prompt_id: str):
        from comfyui_harness.generation_run import RunResult

        return RunResult(True, "act_sweep/dap_s6000_00001_.png")


def _run(**kw) -> GenerationRun:
    base = dict(
        run_name="dap_s6000",
        checkpoint_path="ckpt.safetensors",
        positive_prompt="pos",
        negative_prompt="neg",
        seed=6000,
        steps=10,
        cfg=5.5,
        sampler="euler",
        scheduler="normal",
        width=832,
        height=1216,
        output_prefix="act_sweep/dap_s6000",
        loras=[],
        metadata={
            "act": "dap",
            "prompt_parts": {"quality": "q", "act": "a"},
            "seed_role": "screening",
        },
    )
    base.update(kw)
    return GenerationRun(**base)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "miga.db"


def test_get_run_returns_queue_time_fields(db_path: Path):
    with GenerationRuns(_FakeClient(), db_path, record_miga=True) as runs:
        handle = runs.submit(_run())
        runs.wait(handle)
    rec = get_run(handle.run_id, db_path=db_path)
    assert rec is not None
    assert rec["source"] == "miga"
    assert rec["positive_prompt"] == "pos"
    assert rec["prompt_parts"]["quality"] == "q"
    assert rec["seed_role"] == "screening"
    assert rec["checkpoint"] == "ckpt.safetensors"
    assert rec["output_path"] == "act_sweep/dap_s6000_00001_.png"


def test_iter_runs_orders_and_filters_canonical_records(db_path: Path):
    with GenerationRuns(_FakeClient(), db_path, record_miga=True) as runs:
        first = runs.submit(_run(metadata={"exercise_id": "ex-a", "axis_value": "first"}))
        runs.wait(first)
        second = runs.submit(_run(metadata={"exercise_id": "ex-b", "axis_value": "second"}))
        runs.wait(second)

    ascending = list(iter_runs(db_path, exercise_id="ex-a"))
    descending = list(iter_runs(db_path, newest_first=True))
    assert [row["id"] for row in ascending] == [first.run_id]
    assert ascending[0]["metadata"]["axis_value"] == "first"
    assert [row["id"] for row in descending] == [second.run_id, first.run_id]


def test_get_run_by_output_matches_filename(db_path: Path):
    with GenerationRuns(_FakeClient(), db_path, record_miga=True) as runs:
        handle = runs.submit(_run())
        runs.wait(handle)
    rec = get_run_by_output(
        Path("D:/somewhere/act_sweep/dap_s6000_00001_.png"), db_path=db_path
    )
    assert rec is not None
    assert rec["id"] == handle.run_id


def test_record_for_insight_prefers_miga_over_png(db_path: Path):
    with GenerationRuns(_FakeClient(), db_path, record_miga=True) as runs:
        handle = runs.submit(_run())
        runs.wait(handle)

    def _boom(_path):
        raise AssertionError("PNG recovery should not run when miga row exists")

    with patch("comfyui_harness.run_record.recover_from_png", _boom):
        rec = record_for_insight("act_sweep/dap_s6000_00001_.png", db_path=db_path)
    assert rec["id"] == handle.run_id
    assert rec["source"] == "miga"


def test_recover_from_png_maps_normalized_fields(tmp_path: Path):
    fake = {
        "format": "comfyui",
        "checkpoint": "x.safetensors",
        "seed": 42,
        "cfg": 5.0,
        "steps": 12,
        "sampler": "euler",
        "positive_prompt": "hello",
        "negative_prompt": "bad",
        "width": 832,
        "height": 1216,
    }
    png = tmp_path / "img.png"
    png.write_bytes(b"not-a-real-png")
    import png_metadata_normalize as pmn

    with patch.object(pmn, "extract", return_value=(fake, None)):
        rec = recover_from_png(png)
    assert rec["source"] == "png_recovery"
    assert rec["seed"] == 42
    assert rec["checkpoint"] == "x.safetensors"
    assert rec["positive_prompt"] == "hello"
    assert rec["prompt_parts"] is None
