"""Reconcile terminal ComfyUI history into Miga and its Run Index projection."""
from __future__ import annotations

import logging
import sqlite3
import threading
from pathlib import Path
from typing import Callable

import requests

from comfyui_harness.db import MIGA_DB
from comfyui_harness.generation_run import GenerationRuns, HttpComfyClient
from comfyui_harness.paths import MATRIX_SEEDS_OUT

log = logging.getLogger(__name__)


def reconcile_finished_runs(
    *,
    db_path: Path = MIGA_DB,
    base_url: str = "http://127.0.0.1:8188",
    output_dir: Path = MATRIX_SEEDS_OUT,
    history_limit: int = 100,
    apply: bool = False,
    get_json: Callable = requests.get,
    run_store_factory: Callable | None = None,
) -> dict:
    """Persist terminal history for matching nonterminal Miga rows.

    Prompt IDs must appear in recent ComfyUI history and be absent from the
    live queue. This exact-ID match avoids guessing from names or output files.
    Existing terminal rows and unresolved deliveries are left untouched.
    """
    if not 1 <= history_limit <= 1000:
        raise ValueError("history_limit must be between 1 and 1000")
    base_url = base_url.rstrip("/")
    try:
        queue_response = get_json(f"{base_url}/queue", timeout=10)
        queue_response.raise_for_status()
        queue_data = queue_response.json()
        history_response = get_json(
            f"{base_url}/history",
            params={"max_items": history_limit},
            timeout=15,
        )
        history_response.raise_for_status()
        history = history_response.json()
    except requests.RequestException as exc:
        return {
            "checked": 0,
            "candidates": 0,
            "completed_candidates": 0,
            "failed_candidates": 0,
            "applied": apply,
            "completed": 0,
            "failed": 0,
            "pending": 0,
            "errors": [str(exc)],
        }

    queued_ids = {
        str(item[1])
        for key in ("queue_running", "queue_pending")
        for item in queue_data.get(key, [])
        if isinstance(item, (list, tuple)) and len(item) > 1
    }
    terminal_history = {
        str(prompt_id): (
            "failed"
            if entry["status"].get("status_str") == "error"
            else "completed"
        )
        for prompt_id, entry in history.items()
        if isinstance(entry, dict)
        and isinstance(entry.get("status"), dict)
        and (
            entry["status"].get("completed")
            or entry["status"].get("status_str") == "error"
        )
    }
    terminal_history = {pid: state for pid, state in terminal_history.items() if pid not in queued_ids}
    terminal_history_ids = set(terminal_history)

    if not terminal_history_ids:
        return {"checked": 0, "candidates": 0, "completed_candidates": 0,
                "failed_candidates": 0, "applied": apply,
                "completed": 0, "failed": 0, "pending": 0, "errors": []}

    conn = sqlite3.connect(str(db_path))
    try:
        prompt_to_run = {
            str(prompt_id): int(run_id)
            for run_id, prompt_id in conn.execute(
                """SELECT id, comfyui_prompt_id FROM generation_runs
                   WHERE status IN ('pending','running')
                     AND comfyui_prompt_id IS NOT NULL"""
            )
        }
    finally:
        conn.close()

    run_ids = [prompt_to_run[prompt_id] for prompt_id in terminal_history_ids if prompt_id in prompt_to_run]
    candidate_prompt_ids = [pid for pid in terminal_history_ids if pid in prompt_to_run]
    summary = {
        "checked": len(run_ids),
        "candidates": len(run_ids),
        "completed_candidates": sum(terminal_history[pid] == "completed" for pid in candidate_prompt_ids),
        "failed_candidates": sum(terminal_history[pid] == "failed" for pid in candidate_prompt_ids),
        "applied": apply,
        "completed": 0,
        "failed": 0,
        "pending": 0,
        "errors": [],
    }
    if not run_ids:
        return summary
    if not apply:
        return summary

    factory = run_store_factory or (
        lambda: GenerationRuns(
            HttpComfyClient(base_url=base_url, output_dir=output_dir),
            db_path=db_path,
            record_miga=True,
        )
    )
    with factory() as run_store:
        for run_id in sorted(run_ids):
            try:
                result = run_store.resume(run_id, wait=False)
            except Exception as exc:  # one damaged record must not block its siblings
                summary["errors"].append(f"run {run_id}: {exc}")
                continue
            if result.ok:
                summary["completed"] += 1
            elif result.error == "pending":
                summary["pending"] += 1
            else:
                summary["failed"] += 1
    return summary


class RunCompletionMonitor:
    """Small daemon loop that saves terminal ComfyUI outcomes while the Hub runs."""

    def __init__(self, *, interval_seconds: float = 5.0, history_limit: int = 100):
        self.interval_seconds = interval_seconds
        self.history_limit = history_limit
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="miga-run-completion-monitor",
            daemon=True,
        )
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=timeout)

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                summary = reconcile_finished_runs(history_limit=self.history_limit, apply=True)
                if summary["completed"] or summary["failed"] or summary["errors"]:
                    log.info("Miga completion reconciliation: %s", summary)
            except Exception:
                log.exception("Miga completion reconciliation failed")
            self._stop.wait(self.interval_seconds)
