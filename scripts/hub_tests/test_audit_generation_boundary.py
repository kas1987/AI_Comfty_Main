"""Tests for scripts/audit_generation_boundary.py (ADR 0004)."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_generation_boundary import audit_generation_boundary  # noqa: E402

REPO_ROOT = SCRIPTS_DIR.parent


def test_metric_registry_in_hub_script_is_an_error(tmp_path: Path) -> None:
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    (scripts / "bad_metric.py").write_text("from x import METRIC_REGISTRY\n", encoding="utf-8")
    report = audit_generation_boundary(scripts)
    assert not report["ok"]
    assert any("METRIC_REGISTRY" in item["message"] for item in report["findings"])


def test_repository_scripts_keep_the_generation_boundary() -> None:
    report = audit_generation_boundary(REPO_ROOT / "scripts")
    assert report["ok"], report["findings"]
