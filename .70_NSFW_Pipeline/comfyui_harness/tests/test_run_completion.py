from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[2]
if str(_PIPELINE) not in sys.path:
    sys.path.insert(0, str(_PIPELINE))

from comfyui_harness.generation_run import RunResult, SCHEMA  # noqa: E402
from comfyui_harness.run_completion import reconcile_finished_runs  # noqa: E402


class Response:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeRunStore:
    def __init__(self):
        self.resumed = []

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def resume(self, run_id, *, wait):
        self.resumed.append((run_id, wait))
        return RunResult(True, output_path=f"matrix/run-{run_id}.png")


def _miga(path: Path):
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA)
    for run_id, status, prompt_id in (
        (1, "running", "finished"),
        (2, "running", "still-queued"),
        (3, "completed", "already-terminal"),
        (4, "running", "not-in-history"),
    ):
        conn.execute(
            """INSERT INTO generation_runs
               (id, run_name, positive_prompt, seed, status, comfyui_prompt_id)
               VALUES (?, ?, 'p', ?, ?, ?)""",
            (run_id, f"run-{run_id}", run_id, status, prompt_id),
        )
    conn.commit()
    conn.close()


def test_reconciler_only_resumes_terminal_history_not_live_or_unmatched(tmp_path):
    db_path = tmp_path / "miga.db"
    _miga(db_path)
    store = FakeRunStore()
    calls = []

    def get_json(url, **kwargs):
        calls.append((url, kwargs))
        if url.endswith("/queue"):
            return Response({"queue_running": [], "queue_pending": [[0, "still-queued"]]})
        return Response(
            {
                "finished": {"status": {"completed": True, "status_str": "success"}},
                "still-queued": {"status": {"completed": True, "status_str": "success"}},
                "already-terminal": {"status": {"completed": True, "status_str": "success"}},
            }
        )

    result = reconcile_finished_runs(
        db_path=db_path,
        base_url="http://comfy.test/",
        apply=True,
        get_json=get_json,
        run_store_factory=lambda: store,
    )

    assert result == {
        "checked": 1,
        "candidates": 1,
        "completed_candidates": 1,
        "failed_candidates": 0,
        "applied": True,
        "completed": 1,
        "failed": 0,
        "pending": 0,
        "errors": [],
    }
    assert store.resumed == [(1, False)]
    assert calls[0][0] == "http://comfy.test/queue"
    assert calls[1][0] == "http://comfy.test/history"
    assert calls[1][1]["params"] == {"max_items": 100}


def test_reconciler_dry_run_reports_candidates_without_resuming(tmp_path):
    db_path = tmp_path / "miga.db"
    _miga(db_path)
    store = FakeRunStore()

    def get_json(url, **_kwargs):
        if url.endswith("/queue"):
            return Response({"queue_running": [], "queue_pending": []})
        return Response({"finished": {"status": {"completed": True, "status_str": "success"}}})

    result = reconcile_finished_runs(
        db_path=db_path,
        get_json=get_json,
        run_store_factory=lambda: store,
    )

    assert result["candidates"] == 1
    assert result["completed_candidates"] == 1
    assert result["failed_candidates"] == 0
    assert result["applied"] is False
    assert store.resumed == []


def test_reconciler_rejects_unbounded_history_scan():
    try:
        reconcile_finished_runs(history_limit=0)
    except ValueError as exc:
        assert "history_limit" in str(exc)
    else:
        raise AssertionError("invalid history limit should be rejected")
