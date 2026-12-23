"""Test workflow audit classification and tracked-bytes hygiene without running maintenance."""

import importlib.util
import shutil
import subprocess
from pathlib import Path

import pytest

_HYGIENE_PATH = Path(__file__).resolve().parents[1] / "check_hygiene.py"
_HYGIENE_SPEC = importlib.util.spec_from_file_location("check_hygiene", _HYGIENE_PATH)
assert _HYGIENE_SPEC is not None and _HYGIENE_SPEC.loader is not None
check_hygiene = importlib.util.module_from_spec(_HYGIENE_SPEC)
_HYGIENE_SPEC.loader.exec_module(check_hygiene)


def test_only_known_workflow_and_plate_pairs_are_informational() -> None:
    powershell = shutil.which("powershell") or shutil.which("pwsh")
    if powershell is None:
        pytest.skip("PowerShell is required")

    script = Path(__file__).resolve().parents[1] / "weekly_hub_maintenance.ps1"
    script_path = str(script).replace("'", "''")
    result = subprocess.run(
        [
            powershell,
            "-NoProfile",
            "-NonInteractive",
            "-Command",
            rf"""
$ErrorActionPreference = 'Stop'
$ast = [System.Management.Automation.Language.Parser]::ParseFile(
    '{script_path}', [ref]$null, [ref]$null)
$classifier = $ast.Find({{
    param($node)
    $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and
        $node.Name -eq 'Test-LoadImagePlateOnly'
}}, $false)
. ([scriptblock]::Create($classifier.Extent.Text))
$demo = '  [BROKEN] workflows/Bench/Krea2_Extras/Lusty Keep Latent.json'
$demoWin = '  [BROKEN] workflows/Bench\Krea2_Extras\Lusty Keep Latent.json'
$production = '  [BROKEN] workflows/StudioShoot/Production.json'
$loaderError = '        XX  LoadImage#42 image: value not offered -- pigeon_src.png'
Test-LoadImagePlateOnly -Lines @($demo, $loaderError)
Test-LoadImagePlateOnly -Lines @($demoWin, $loaderError)
Test-LoadImagePlateOnly -Lines @($production, $loaderError)
Test-LoadImagePlateOnly -Lines @($demo, $loaderError, $production, $loaderError)
Test-LoadImagePlateOnly -Lines @(
    $demo, '        XX  LoadImage#42 image: value not offered -- unknown.png')
""",
        ],
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    assert result.stdout.splitlines() == ["True", "True", "False", "False", "False"]


def _git(repo: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )


def _staged_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    (repo / ".gitattributes").write_text("* -text\n", encoding="utf-8")
    return repo


def test_hygiene_size_checks_tracked_binaries_from_the_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    repo = _staged_repo(tmp_path)
    (repo / "ok.txt").write_text("clean\n", encoding="utf-8")
    (repo / "small.png").write_bytes(b"\x89PNG\r\n" + b"x" * 64)
    oversized = repo / "huge.zip"
    oversized.write_bytes(b"PK" + b"z" * (check_hygiene.MAX_KB * 1024 + 1))
    _git(repo, "add", "-A")

    monkeypatch.setattr(check_hygiene, "REPO_ROOT", repo)
    assert check_hygiene.main() == 1
    failed = capsys.readouterr().out
    assert "tracked file exceeds" in failed
    assert "huge.zip" in failed
    assert "tracked path has no blob in the index: small.png" not in failed
    assert "tracked path has no blob in the index: huge.zip" not in failed

    oversized.write_bytes(b"PK" + b"z" * 64)
    _git(repo, "add", "-A")
    assert check_hygiene.main() == 0
    passed = capsys.readouterr().out
    assert "PASSED" in passed
    assert "small.png" not in passed
    assert "huge.zip" not in passed
