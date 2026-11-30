from __future__ import annotations

from pathlib import Path
import sys

_PIPELINE = Path(__file__).resolve().parents[2]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))
_SCRIPTS = _PIPELINE / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from comfyui_harness.sweep_batch import (  # noqa: E402
    SweepBatchRecord,
    SweepBatchRun,
    render_sweep_batch,
    write_sweep_batch,
)
from comfyui_harness.generation_run import build_graph  # noqa: E402
from scripts.act_sweep import build_workflow, make_run, parse_review_response  # noqa: E402
from scripts.ethnicity_sweep import (  # noqa: E402
    ACTS,
    CHARACTERS,
    _ethnicity_batch_record,
    make_run as make_ethnicity_run,
    run as run_ethnicity_sweep,
)


def _record() -> SweepBatchRecord:
    return SweepBatchRecord(
        sweep_id="act_sweep",
        batch_id="act_sweep_test",
        question="Does the act prompt render?",
        scope="1 act × 2 seeds = 2 planned runs",
        runs=(
            SweepBatchRun(
                run_id=21,
                label="dap",
                run_name="dap_1",
                seed=1,
                status="completed",
                output_path="D:/out/a.png",
                review_label="B+",
                observation="holds on framing",
                proposed_action="keep this act",
            ),
            SweepBatchRun(
                run_id=22,
                label="anal",
                run_name="anal_2",
                seed=2,
                status="failed",
            ),
        ),
        evaluator="reviewer",
        rubric="act-sweep-letter/v1",
        readout="dap=B+",
        claim_and_limits="screening only",
        confidence="low",
        disposition="review pending",
        consolidated_into="none",
        next_slice="held-out confirmation",
    )


def test_render_keeps_exact_run_ids_categorical_review_and_closeout_fields():
    text = render_sweep_batch(_record())
    assert "Miga run IDs `21–22`" in text
    assert "| 21 | dap | 1 | completed |" in text
    assert "| 22 | anal | 2 | failed |" in text
    assert "| B+ | holds on framing | keep this act |" in text
    assert "- Confidence: low" in text
    assert "- Next slice: held-out confirmation" in text
    assert "numeric score" not in text.lower()


def test_writer_replaces_record_atomically(tmp_path):
    target = tmp_path / "BATCH_test.md"
    assert write_sweep_batch(target, _record()) == target
    first = target.read_text(encoding="utf-8")
    changed = _record()
    write_sweep_batch(target, changed)
    assert target.read_text(encoding="utf-8") == first
    assert not target.with_suffix(".md.tmp").exists()


def test_review_parser_accepts_label_note_and_blank_skip():
    assert parse_review_response(" b+ | framing holds ") == ("B+", "framing holds")
    assert parse_review_response("  ") == (None, "")


def test_review_parser_rejects_unknown_labels():
    try:
        parse_review_response("8")
    except ValueError as exc:
        assert "S+, B+, B, F" in str(exc)
    else:
        raise AssertionError("invalid categorical label should be rejected")


def test_batch_identity_is_record_metadata_and_does_not_change_graph():
    baseline = make_run("dap", 6000)
    batched = make_run("dap", 6000, session_name="session", sweep_batch_id="act_sweep_batch")
    assert batched.metadata["sweep_id"] == "act_sweep"
    assert batched.metadata["sweep_batch_id"] == "act_sweep_batch"
    # The persisted batch/session metadata is deliberately outside the workflow graph.
    assert build_graph(baseline) == build_graph(batched)
    assert build_workflow("dap", 6000) == build_graph(baseline)


def test_ethnicity_batch_record_preserves_generation_only_status():
    char = next(iter(CHARACTERS))
    act = next(iter(ACTS))
    batch_id = "ethnicity_sweep_bsy_test"
    plain = make_ethnicity_run(char, act, 4000)
    batched = make_ethnicity_run(char, act, 4000, "test_session", batch_id)
    assert batched.metadata["sweep_batch_id"] == batch_id
    assert build_graph(plain) == build_graph(batched)

    record = _ethnicity_batch_record(
        batch_id,
        [char],
        [act],
        [(char, act, [4000])],
        [
            {
                "run_id": 71,
                "run_name": batched.run_name,
                "char": char,
                "act": act,
                "seed": 4000,
                "status": "completed",
                "prompt_id": "prompt-71",
                "output_path": "D:/out/image.png",
                "workflow_path": "D:/out/workflow.json",
            }
        ],
        "test_session",
    )
    markdown = render_sweep_batch(record)
    assert "Miga run IDs `71`" in markdown
    assert "Confidence: insufficient" in markdown
    assert "visual_review_pending" in markdown
    assert "No visual findings recorded" in markdown


def test_ethnicity_run_writes_batch_record_with_exact_generated_run_ids(tmp_path, monkeypatch):
    import scripts.ethnicity_sweep as ethnicity_sweep

    class FakeRuns:
        next_id = 100

        def __init__(self, _client, record_miga=False):
            self.records = {}

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def submit(self, generation):
            self.next_id += 1
            self.records[self.next_id] = {
                "status": "running",
                "output_path": None,
                "metadata": generation.metadata,
            }
            return type("Handle", (), {"run_id": self.next_id, "prompt_id": f"p{self.next_id}"})()

        def wait(self, handle):
            self.records[handle.run_id].update(status="completed", output_path=f"out/{handle.run_id}.png")
            return type("Result", (), {"ok": True, "error": None})()

        def record(self, run_id):
            return self.records[run_id]

    monkeypatch.setattr(ethnicity_sweep, "OUT_DIR", tmp_path / "out")
    monkeypatch.setattr(ethnicity_sweep, "_BATCH_ROOT", tmp_path / "batches")
    monkeypatch.setattr(ethnicity_sweep, "wait_for_comfy", lambda: True)
    monkeypatch.setattr(ethnicity_sweep, "GenerationRuns", FakeRuns)

    char = next(iter(CHARACTERS))
    act = next(iter(ACTS))
    rows = run_ethnicity_sweep([char], [act], [4000], session_name="test-session")
    assert rows
    assert all(row["status"] == "completed" for row in rows)
    batch_files = list((tmp_path / "batches").glob("BATCH_*.md"))
    assert len(batch_files) == 1
    batch_text = batch_files[0].read_text(encoding="utf-8")
    assert all(f"| {row['run_id']} |" in batch_text for row in rows)
    assert "visual_review_pending" in batch_text
