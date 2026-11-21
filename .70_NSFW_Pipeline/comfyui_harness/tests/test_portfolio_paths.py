"""Portfolio path seam: db_paths and comfyui_harness.paths must agree."""
from __future__ import annotations

import sys
from pathlib import Path

_PIPELINE = Path(__file__).resolve().parents[2]
_SCRIPTS = _PIPELINE / "scripts"
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

import db_paths
from comfyui_harness import paths as harness_paths


def test_harness_reexports_match_db_paths():
    for name in harness_paths.__all__:
        assert getattr(harness_paths, name) == getattr(db_paths, name), name


def test_live_output_under_studio_lib():
    assert db_paths.MATRIX_SEEDS_OUT == db_paths.COMFY_LIVE_OUT
    assert db_paths.MEDIA_ROOT == Path(r"D:\.000_AI_Studio_Lib") / "media"
    assert db_paths.MATRIX_SEEDS_OUT == db_paths.MEDIA_ROOT / ".01_StudioShoot"


def test_archive_matches_data_reliance_migration():
    expected = (
        Path(r"D:\.000_AI_Studio_Lib")
        / "media"
        / "archive"
        / "pipeline_migration_2026-10-13"
        / ".01_OUT"
    )
    assert db_paths.ARCHIVE_OUT == expected
    assert db_paths.REGISTRY_PATH == expected / "00_ComfyUI_Master_Registry.json"


def test_miga_db_under_hub_dbs():
    assert db_paths.MIGA_DB == db_paths.HUB_ROOT / ".80_DBs" / "pipeline" / "miga.db"