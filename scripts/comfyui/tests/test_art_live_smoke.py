"""Live Art smoke tests — run only when ComfyUI-Art is listening on :8188.

Skipped automatically when the port is closed (CI and offline workstations).
Run after launch:

    .venv\\Scripts\\python.exe ..\\..\\comfyui\\launch.py art   # separate terminal
    pytest scripts/comfyui/tests/test_art_live_smoke.py -q
"""

from __future__ import annotations

import socket
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2]
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from comfyui.profiles import ART, ReadinessReport, probe_profile  # noqa: E402


def _art_port_open(timeout: float = 0.5) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", ART.port), timeout=timeout):
            return True
    except OSError:
        return False


@pytest.fixture(scope="module")
def live_art_report() -> ReadinessReport:
    if not _art_port_open():
        pytest.skip(f"ComfyUI Art is not listening on 127.0.0.1:{ART.port}")
    return probe_profile(ART, timeout=30.0)


def test_live_art_profile_readiness(live_art_report: ReadinessReport) -> None:
    assert live_art_report.ready, live_art_report.issues
    assert live_art_report.profile == "art"
    assert live_art_report.comfyui_version, f"missing comfyui_version; issues={live_art_report.issues}"


def test_live_art_queue_endpoint(live_art_report: ReadinessReport) -> None:
    assert isinstance(live_art_report.queue_running, int), live_art_report.issues
    assert isinstance(live_art_report.queue_pending, int), live_art_report.issues
    assert live_art_report.queue_running >= 0
    assert live_art_report.queue_pending >= 0