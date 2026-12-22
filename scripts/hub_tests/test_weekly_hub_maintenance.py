"""Test workflow audit classification without running maintenance."""

import shutil
import subprocess
from pathlib import Path

import pytest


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
