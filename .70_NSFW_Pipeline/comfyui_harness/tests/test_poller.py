"""L1 tests for poller.py — all HTTP calls mocked."""

from __future__ import annotations

from pathlib import Path
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch, call
import pytest
import requests

from comfyui_harness.poller import COMFY_OUTPUT_DIR, PollResult, poll, wait_for_queue_clear


def _mock_get(responses: list[dict]):
    """Return a side_effect function that yields successive response dicts."""
    call_count = {"n": 0}

    def side_effect(url, **kwargs):
        idx = min(call_count["n"], len(responses) - 1)
        call_count["n"] += 1
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = responses[idx]
        return mock_resp

    return side_effect


PID = "test-prompt-id-abc"


def _completed_response(
    pid: str, filename: str = "ComfyUI_00001_.png", subfolder: str = ""
) -> dict:
    return {
        pid: {
            "status": {
                "completed": True,
                "status_str": "success",
                "messages": [["execution_success", {"timestamp": 1791240106723}]],
            },
            "outputs": {
                "9": {"images": [{"filename": filename, "subfolder": subfolder, "type": "output"}]}
            },
        }
    }


def _pending_response(pid: str) -> dict:
    return {pid: {"status": {"completed": False, "status_str": "executing"}, "outputs": {}}}


def _error_response(pid: str) -> dict:
    return {
        pid: {
            "status": {"completed": False, "status_str": "error", "messages": ["OOM"]},
            "outputs": {},
        }
    }


# ── poll: success cases ───────────────────────────────────────────────────────


def test_poll_completes_immediately() -> None:
    responses = [_completed_response(PID)]
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=_mock_get(responses)),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = poll(PID, timeout_seconds=30)

    assert result.success is True
    assert result.prompt_id == PID
    assert len(result.output_paths) == 1
    assert result.output_paths[0] == COMFY_OUTPUT_DIR / "ComfyUI_00001_.png"
    assert result.completed_at == datetime.fromtimestamp(
        1791240106.723, tz=timezone.utc
    ).strftime("%Y-%m-%dT%H:%M:%SZ")


def test_poll_completes_after_pending() -> None:
    responses = [_pending_response(PID), _pending_response(PID), _completed_response(PID)]
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=_mock_get(responses)),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = poll(PID, timeout_seconds=30)

    assert result.success is True


def test_poll_subfolder_path_resolution() -> None:
    responses = [_completed_response(PID, filename="out.png", subfolder="harness")]
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=_mock_get(responses)),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = poll(PID, timeout_seconds=30)

    assert result.output_paths[0] == COMFY_OUTPUT_DIR / "harness" / "out.png"


def test_poll_multiple_images() -> None:
    multi = {
        PID: {
            "status": {"completed": True, "status_str": "success"},
            "outputs": {
                "9": {
                    "images": [
                        {"filename": "img_001.png", "subfolder": "", "type": "output"},
                        {"filename": "img_002.png", "subfolder": "", "type": "output"},
                    ]
                }
            },
        }
    }
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=_mock_get([multi])),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = poll(PID, timeout_seconds=30)

    assert len(result.output_paths) == 2


def test_poll_elapsed_seconds_populated() -> None:
    responses = [_completed_response(PID)]
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=_mock_get(responses)),
        patch("comfyui_harness.poller.time.sleep"),
        patch("comfyui_harness.poller.time.monotonic", side_effect=[0.0, 5.5, 5.5]),
    ):
        result = poll(PID, timeout_seconds=30)

    assert result.elapsed_seconds >= 0.0


# ── poll: error / timeout cases ───────────────────────────────────────────────


def test_poll_error_status_returns_failure() -> None:
    responses = [_error_response(PID)]
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=_mock_get(responses)),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = poll(PID, timeout_seconds=30)

    assert result.success is False
    assert result.error is not None
    assert "OOM" in result.error


def test_poll_timeout_raises() -> None:
    # Always returns pending — never completes
    responses = [_pending_response(PID)]

    call_count = {"n": 0}

    def side_effect(url, **kwargs):
        call_count["n"] += 1
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = _pending_response(PID)
        return mock_resp

    # Simulate monotonic time advancing past timeout on first iteration
    times = [0.0, 0.0, 31.0]  # start, loop check, deadline check
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=side_effect),
        patch("comfyui_harness.poller.time.sleep"),
        patch("comfyui_harness.poller.time.monotonic", side_effect=times),
    ):
        with pytest.raises(TimeoutError, match="did not complete"):
            poll(PID, timeout_seconds=30)


def test_poll_missing_prompt_id_in_response() -> None:
    # Response doesn't contain our prompt_id yet (queue delay)
    responses = [{"other-id": {}}, _completed_response(PID)]
    with (
        patch("comfyui_harness.poller.requests.get", side_effect=_mock_get(responses)),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = poll(PID, timeout_seconds=30)

    assert result.success is True


def test_poll_http_error_retries() -> None:
    """Network error on first call should retry, not crash."""
    call_count = {"n": 0}

    def side_effect(url, **kwargs):
        call_count["n"] += 1
        if call_count["n"] == 1:
            raise requests.exceptions.ConnectionError("Network down")
        mock_resp = MagicMock()
        mock_resp.raise_for_status.return_value = None
        mock_resp.json.return_value = _completed_response(PID)
        return mock_resp

    with (
        patch("comfyui_harness.poller.requests.get", side_effect=side_effect),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = poll(PID, timeout_seconds=30)

    assert result.success is True


# ── wait_for_queue_clear ──────────────────────────────────────────────────────


def test_queue_clear_returns_true_when_empty() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"queue_running": [], "queue_pending": []}

    with (
        patch("comfyui_harness.poller.requests.get", return_value=mock_resp),
        patch("comfyui_harness.poller.time.sleep"),
    ):
        result = wait_for_queue_clear(max_wait=10)

    assert result is True


def test_queue_clear_returns_false_on_timeout() -> None:
    mock_resp = MagicMock()
    mock_resp.raise_for_status.return_value = None
    mock_resp.json.return_value = {"queue_running": [["job1"]], "queue_pending": []}

    times = [0.0, 0.0, 61.0]
    with (
        patch("comfyui_harness.poller.requests.get", return_value=mock_resp),
        patch("comfyui_harness.poller.time.sleep"),
        patch("comfyui_harness.poller.time.monotonic", side_effect=times),
    ):
        result = wait_for_queue_clear(max_wait=60)

    assert result is False
