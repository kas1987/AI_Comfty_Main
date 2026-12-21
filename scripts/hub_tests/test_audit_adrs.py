"""Tests for scripts/audit_adrs.py."""

from __future__ import annotations

import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from audit_adrs import audit_adrs, main, parse_adr  # noqa: E402

REPO_ROOT = SCRIPTS_DIR.parent
ADR_DIR = REPO_ROOT / "docs" / "adr"

GOOD_ADR = """# ADR 0009: A test record

- **Status:** Proposed
- **Implementation:** Not started
- **Verified by:** `scripts/audit_adrs.py`
- **Date:** 2026-12-19
- **Decision owners:** Not recorded
- **Supersedes:** None

## Context

Names `scripts/audit_adrs.py`, which exists, and `scripts/missing_file.py`, which does not.
"""

README_ROW = "| `docs/adr/0009-a-test-record.md` | test | Proposed |\n"


def _write_adr(tmp_path: Path, name: str, text: str) -> Path:
    adr_dir = tmp_path / "docs" / "adr"
    adr_dir.mkdir(parents=True, exist_ok=True)
    path = adr_dir / name
    path.write_text(text, encoding="utf-8")
    return path


def test_parse_headers_status_and_supersedes(tmp_path: Path) -> None:
    path = _write_adr(tmp_path, "0009-a-test-record.md", GOOD_ADR)
    parsed = parse_adr(path, REPO_ROOT)
    assert parsed["number"] == "0009"
    assert parsed["status"] == "proposed"
    assert parsed["implementation"] == "Not started"
    assert parsed["supersedes"] == []
    assert "scripts/audit_adrs.py" in parsed["artifacts"]
    assert parsed["missing_artifacts"] == ["scripts/missing_file.py"]


def test_none_supersedes_yields_no_refs(tmp_path: Path) -> None:
    path = _write_adr(tmp_path, "0009-a-test-record.md", GOOD_ADR)
    assert parse_adr(path, REPO_ROOT)["supersedes"] == []


def test_missing_status_and_readme_row_flagged(tmp_path: Path) -> None:
    _write_adr(tmp_path, "0010-no-header.md", "# ADR 0010: No header\n\n## Context\n\nbody\n")
    report = audit_adrs(tmp_path / "docs" / "adr", REPO_ROOT)
    codes = {(f["adr"], f["code"]) for f in report["findings"]}
    assert ("0010-no-header.md", "missing_status") in codes
    assert ("0010-no-header.md", "missing_readme_row") in codes
    assert not report["ok"]


def test_missing_artifact_is_an_error(tmp_path: Path) -> None:
    _write_adr(tmp_path, "0009-a-test-record.md", GOOD_ADR)
    (tmp_path / "docs" / "adr" / "README.md").write_text(README_ROW, encoding="utf-8")
    report = audit_adrs(tmp_path / "docs" / "adr", REPO_ROOT)
    errors = [f for f in report["findings"] if f["severity"] == "error"]
    assert any("scripts/missing_file.py" in f["message"] for f in errors)
    assert not report["ok"]
    assert report["has_warnings"]  # proposed_unsettled


def test_supersedes_asymmetry_flagged(tmp_path: Path) -> None:
    old = GOOD_ADR.replace("0009", "0008")
    _write_adr(tmp_path, "0008-old.md", old)
    new = GOOD_ADR.replace("Supersedes:** None", "Supersedes:** ADR-0008")
    _write_adr(tmp_path, "0009-a-test-record.md", new)
    (tmp_path / "docs" / "adr" / "README.md").write_text(README_ROW, encoding="utf-8")
    report = audit_adrs(tmp_path / "docs" / "adr", REPO_ROOT)
    assert any(f["code"] == "asymmetric_supersedes" for f in report["findings"])


def test_strict_exit_codes(tmp_path: Path) -> None:
    _write_adr(tmp_path, "0010-no-header.md", "# ADR 0010: No header\n\n## Context\n\nbody\n")
    adr_dir = str(tmp_path / "docs" / "adr")
    assert main(["--adr-dir", adr_dir, "--repo-root", str(REPO_ROOT), "--strict"]) == 1
    assert main(["--adr-dir", adr_dir, "--repo-root", str(REPO_ROOT)]) == 0


def test_repository_adrs_are_clean() -> None:
    if not ADR_DIR.is_dir():
        return
    report = audit_adrs(ADR_DIR, REPO_ROOT)
    errors = [f for f in report["findings"] if f["severity"] == "error"]
    assert errors == [], errors
