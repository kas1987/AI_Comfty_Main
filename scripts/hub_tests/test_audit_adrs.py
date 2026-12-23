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


def test_sql_artifact_valid_passes(tmp_path: Path) -> None:
    sql_path = tmp_path / "docs" / "rly" / "schema" / "rly_bust_baseline_v1.sql"
    sql_path.parent.mkdir(parents=True, exist_ok=True)
    sql_path.write_text("CREATE TABLE demo (id INTEGER PRIMARY KEY);\n", encoding="utf-8")
    adr = (
        "# ADR 0032: SQL artifact ok\n\n"
        "- **Status:** Accepted\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\n"
        "Uses `docs/rly/schema/rly_bust_baseline_v1.sql`.\n"
    )
    _write_adr(tmp_path, "0032-sql-ok.md", adr)
    (tmp_path / "docs" / "adr" / "README.md").write_text(
        "| Record | Subject | Status/date/owner evidence |\n"
        "|---|---|---|\n"
        "| `docs/adr/0032-sql-ok.md` | sql ok | Accepted 2026-12-23; User + Agent |\n",
        encoding="utf-8",
    )
    report = audit_adrs(tmp_path / "docs" / "adr", tmp_path)
    assert report["ok"]
    assert report["findings"] == []
    assert report["adrs"][0]["artifacts"] == ["docs/rly/schema/rly_bust_baseline_v1.sql"]


def test_sql_artifact_missing_fails(tmp_path: Path) -> None:
    adr = (
        "# ADR 0032: SQL artifact missing\n\n"
        "- **Status:** Accepted\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\n"
        "Uses `docs/rly/schema/missing.sql` and `scripts/missing.sql`.\n"
    )
    _write_adr(tmp_path, "0032-sql-missing.md", adr)
    (tmp_path / "docs" / "adr" / "README.md").write_text(
        "| `docs/adr/0032-sql-missing.md` | sql missing | Accepted 2026-12-23 |\n",
        encoding="utf-8",
    )
    report = audit_adrs(tmp_path / "docs" / "adr", tmp_path)
    missing = [f["message"] for f in report["findings"] if f["code"] == "missing_artifact"]
    assert any("docs/rly/schema/missing.sql" in m for m in missing)
    assert any("scripts/missing.sql" in m for m in missing)
    assert not report["ok"]


def test_readme_status_matching_passes(tmp_path: Path) -> None:
    accepted_adr = (
        "# ADR 0001: Accepted record\n\n"
        "- **Status:** Accepted\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\nbody\n"
    )
    proposed_adr = (
        "# ADR 0002: Proposed record\n\n"
        "- **Status:** Proposed\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\nbody\n"
    )
    _write_adr(tmp_path, "0001-accepted.md", accepted_adr)
    _write_adr(tmp_path, "0002-proposed.md", proposed_adr)
    (tmp_path / "docs" / "adr" / "README.md").write_text(
        "| Record | Subject | Status | Notes |\n"
        "|---|---|---|---|\n"
        "| `docs/adr/0001-accepted.md` | one | Accepted 2026-12-23; User + Agent | ok |\n"
        "| `docs/adr/0002-proposed.md` | two | **Proposed** 2026-12-23 | pending |\n",
        encoding="utf-8",
    )
    report = audit_adrs(tmp_path / "docs" / "adr", tmp_path)
    assert not any(f["code"] == "readme_status_drift" for f in report["findings"])
    assert report["ok"]


def test_readme_status_drift_emits_error(tmp_path: Path) -> None:
    proposed_adr = (
        "# ADR 0034: Still proposed\n\n"
        "- **Status:** Proposed\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\nbody\n"
    )
    superseded_adr = (
        "# ADR 0011: Now superseded\n\n"
        "- **Status:** Superseded\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\nbody\n"
    )
    _write_adr(tmp_path, "0034-still-proposed.md", proposed_adr)
    _write_adr(tmp_path, "0011-now-superseded.md", superseded_adr)
    (tmp_path / "docs" / "adr" / "README.md").write_text(
        "| Record | Subject | Status/date/owner evidence |\n"
        "|---|---|---|\n"
        "| `docs/adr/0034-still-proposed.md` | still proposed | Accepted 2026-12-21; drift |\n"
        "| `docs/adr/0011-now-superseded.md` | old | Accepted 2026-12-21; drift |\n",
        encoding="utf-8",
    )
    report = audit_adrs(tmp_path / "docs" / "adr", tmp_path)
    drifts = [f for f in report["findings"] if f["code"] == "readme_status_drift"]
    assert len(drifts) == 2
    assert all(f["severity"] == "error" for f in drifts)
    assert {f["adr"] for f in drifts} == {
        "0034-still-proposed.md",
        "0011-now-superseded.md",
    }
    assert not report["ok"]


def test_readme_missing_entry_emits_finding(tmp_path: Path) -> None:
    adr = (
        "# ADR 0050: Unlisted record\n\n"
        "- **Status:** Accepted\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\nbody\n"
    )
    _write_adr(tmp_path, "0050-unlisted.md", adr)
    (tmp_path / "docs" / "adr" / "README.md").write_text(
        "| Record | Subject | Status/date/owner evidence |\n"
        "|---|---|---|\n"
        "| `docs/adr/0001-other.md` | other | Accepted 2026-12-21 |\n",
        encoding="utf-8",
    )
    report = audit_adrs(tmp_path / "docs" / "adr", tmp_path)
    codes = {(f["adr"], f["code"]) for f in report["findings"]}
    assert ("0050-unlisted.md", "missing_readme_row") in codes
    assert ("0050-unlisted.md", "readme_status_drift") not in codes
    assert not report["ok"]


def test_proposed_unsettled_warning_preserved(tmp_path: Path) -> None:
    adr = (
        "# ADR 0035: Proposed gate\n\n"
        "- **Status:** Proposed\n"
        "- **Supersedes:** None\n\n"
        "## Context\n\nbody\n"
    )
    _write_adr(tmp_path, "0035-proposed-gate.md", adr)
    (tmp_path / "docs" / "adr" / "README.md").write_text(
        "| Record | Subject | Status/date/owner evidence |\n"
        "|---|---|---|\n"
        "| `docs/adr/0035-proposed-gate.md` | gate | Proposed 2026-12-21; HITL open |\n",
        encoding="utf-8",
    )
    adr_dir = str(tmp_path / "docs" / "adr")
    report = audit_adrs(Path(adr_dir), tmp_path)
    assert report["ok"]
    assert report["has_warnings"]
    assert [f["code"] for f in report["findings"]] == ["proposed_unsettled"]
    assert report["findings"][0]["severity"] == "warn"
    assert main(["--adr-dir", adr_dir, "--repo-root", str(tmp_path), "--strict"]) == 0
    assert main(["--adr-dir", adr_dir, "--repo-root", str(tmp_path), "--strict-all"]) == 1


def test_repository_adrs_are_clean() -> None:
    if not ADR_DIR.is_dir():
        return
    report = audit_adrs(ADR_DIR, REPO_ROOT)
    errors = [f for f in report["findings"] if f["severity"] == "error"]
    assert errors == [], errors
