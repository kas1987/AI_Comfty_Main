from pathlib import Path
import sys

_PIPELINE = Path(__file__).resolve().parents[2]
_SCRIPTS = _PIPELINE / "scripts"
for _path in (_PIPELINE, _SCRIPTS):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from run_batch_throttle import reconcile_completed_runs  # noqa: E402
from comfyui_harness.generation_run import RunResult  # noqa: E402


class FakeRunStore:
    def __init__(self):
        self.resumed = []

    def resume(self, run_id, *, wait):
        self.resumed.append((run_id, wait))
        if run_id == 12:
            return RunResult(True, output_path="matrix/twelve.png")
        return RunResult(False, error="node execution failed")


def test_throttle_drain_reconciles_each_submitted_run_by_miga_id():
    store = FakeRunStore()
    result = reconcile_completed_runs(
        store,
        [{"run_id": 11}, {"run_id": 12}, {"run_id": None}],
    )

    assert store.resumed == [(11, False), (12, False)]
    assert result == [
        {"run_id": 11, "ok": False, "error": "node execution failed"},
        {"run_id": 12, "ok": True, "error": None},
    ]
