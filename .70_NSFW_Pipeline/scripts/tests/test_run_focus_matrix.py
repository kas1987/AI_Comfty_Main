from pathlib import Path
import sys

_PIPELINE = Path(__file__).resolve().parents[2]
_SCRIPTS = _PIPELINE / "scripts"
for _path in (_PIPELINE, _SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from run_focus_matrix import (  # noqa: E402
    _neg_base_for_phase,
    _reconcile_queued_runs,
    apply_checkpoint,
    build_per_subject_runs,
    load_matrix,
    phase_by_id,
)
from comfyui_harness.generation_run import RunResult  # noqa: E402

_PRESS = _PIPELINE / "manual_analysis" / "matrices" / "cum_press_tits_kay_kira" / "MATRIX.json"


class FakeRunStore:
    def __init__(self, results, records=None):
        self.results = results
        self.records = records or {}
        self.resumed = []

    def record(self, run_id):
        return self.records[run_id]

    def resume(self, run_id, *, wait):
        self.resumed.append((run_id, wait))
        return self.results[run_id]


def test_reconcile_wait_ckpt_runs_persists_each_terminal_result_in_run_store():
    queued = [
        {"run_id": 101, "prompt_id": "prompt-101"},
        {"run_id": 102, "prompt_id": "prompt-102"},
        {"run_id": 103, "prompt_id": "prompt-103"},
    ]
    store = FakeRunStore(
        {
            101: RunResult(True, output_path="matrix/a.png", output_paths=["matrix/a.png"]),
            102: RunResult(False, error="node execution failed"),
            103: RunResult(False, error="pending"),
        }
    )

    summary = _reconcile_queued_runs(queued, store)

    assert store.resumed == [(101, False), (102, False), (103, False)]
    assert summary == {"completed": 1, "failed": 1, "pending": 1, "errors": ["run 102: node execution failed"]}
    assert queued == [
        {"run_id": 101, "prompt_id": "prompt-101", "ok": True, "output_path": "matrix/a.png", "error": None},
        {"run_id": 102, "prompt_id": "prompt-102", "ok": False, "output_path": None, "error": "node execution failed"},
        {"run_id": 103, "prompt_id": "prompt-103", "ok": False, "output_path": None, "error": "pending"},
    ]


def test_reconcile_wait_ckpt_runs_skips_rows_without_run_identity():
    queued = [{"run_name": "no-run-id"}]
    store = FakeRunStore({})

    summary = _reconcile_queued_runs(queued, store)

    assert store.resumed == []
    assert summary["completed"] == summary["failed"] == summary["pending"] == 0


def test_reconcile_wait_ckpt_does_not_retry_a_recorded_queue_failure():
    queued = [{"run_id": 104, "prompt_id": None}]
    store = FakeRunStore({}, records={104: {"status": "failed", "output_path": None}})

    summary = _reconcile_queued_runs(queued, store)

    assert store.resumed == []
    assert summary["failed"] == 1


def test_neg_extra_appends_to_checkpoint_neg():
    phase = {"neg_extra": "man, penis"}
    matrix = {"neg_base": "anime, cartoon"}
    assert _neg_base_for_phase(matrix, phase) == "anime, cartoon, man, penis"


def test_press_board_pins_kay_and_kira_atlas_slugs():
    matrix = load_matrix(_PRESS)
    ckpt = matrix["checkpoints"][0]
    m = apply_checkpoint(matrix, ckpt, ckpt_index=1)
    phase = phase_by_id(m, "A0_press_afterglow")
    runs, session = build_per_subject_runs(m, phase)
    assert len(runs) == 2
    slugs = [r.metadata.get("atlas_slug") for r in runs]
    assert slugs == ["kay_lovely_2", "kira_queen"]
    assert "american woman" in runs[0].positive_prompt
    assert "russian woman" in runs[1].positive_prompt
    assert "pressing breasts together" in runs[0].positive_prompt
    assert "man" in runs[0].negative_prompt
    assert "A0_press_afterglow" in session
    assert runs[0].metadata.get("atlas_context")
