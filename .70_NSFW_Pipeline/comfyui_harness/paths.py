"""Re-export canonical portfolio paths from ``scripts.db_paths``."""
from __future__ import annotations

import sys
from pathlib import Path

_SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from db_paths import (  # noqa: E402
    ARCHIVE_OUT,
    COMFY_AUDIO_OUT,
    COMFY_LIVE_OUT,
    COMFY_STUDIO_OUT,
    HUB_ROOT,
    LEGACY_MATRIX_OUT,
    MANUAL_ANALYSIS,
    MATRIX_SEEDS_OUT,
    MEDIA_ROOT,
    PIPELINE_ARCHIVE_OUT,
    PIPELINE_ROOT,
    REGISTRY_PATH,
)

__all__ = [
    "ARCHIVE_OUT",
    "COMFY_AUDIO_OUT",
    "COMFY_LIVE_OUT",
    "COMFY_STUDIO_OUT",
    "HUB_ROOT",
    "LEGACY_MATRIX_OUT",
    "MANUAL_ANALYSIS",
    "MATRIX_SEEDS_OUT",
    "MEDIA_ROOT",
    "PIPELINE_ARCHIVE_OUT",
    "PIPELINE_ROOT",
    "REGISTRY_PATH",
]