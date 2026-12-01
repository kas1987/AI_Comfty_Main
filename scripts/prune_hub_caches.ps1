# Regenerable junk under D:\.000_CUI — safe on any workstation.
# Does NOT touch Models/, HuggingFace weights, venvs, or git-tracked docs.
$ErrorActionPreference = "Continue"
$Root = "D:\.000_CUI"

$removed = @()

# Root scan artifact (never commit; ~100MB+)
foreach ($name in @("file_metadata.csv")) {
    $p = Join-Path $Root $name
    if (Test-Path $p) {
        Remove-Item $p -Force
        $removed += $name
    }
}

Get-ChildItem $Root -Recurse -Directory -Force -ErrorAction SilentlyContinue |
    Where-Object {
        ($_.Name -in @(".pytest_cache", ".mypy_cache", "__pycache__")) -and
        ($_.FullName -notmatch "(\\\.venv\\|\\venv\\|\\node_modules\\)")
    } |
    ForEach-Object {
        Remove-Item $_.FullName -Recurse -Force -ErrorAction SilentlyContinue
        $removed += $_.FullName.Replace("$Root\", "")
    }

$hfLogs = Join-Path $Root "HuggingFace\xet\logs"
if (Test-Path $hfLogs) {
    Remove-Item $hfLogs -Recurse -Force -ErrorAction SilentlyContinue
    $removed += "HuggingFace\xet\logs"
}

$telemetry = Join-Path $Root ".80_DBs\audit_telemetry"
if (Test-Path $telemetry) {
    Get-ChildItem $telemetry -Filter "*.png" -File -ErrorAction SilentlyContinue |
        ForEach-Object {
            Remove-Item $_.FullName -Force
            $removed += $_.Name
        }
}

$promptScoring = Join-Path $Root "ComfyUI-Art\.venv-prompt-scoring"
if (Test-Path $promptScoring) {
    Remove-Item $promptScoring -Recurse -Force -ErrorAction SilentlyContinue
    $removed += "ComfyUI-Art\.venv-prompt-scoring"
}

if ($removed.Count -eq 0) {
    Write-Host "prune_hub_caches: nothing to remove"
    exit 0
}

Write-Host "prune_hub_caches: removed $($removed.Count) paths"
$removed | Select-Object -First 40 | ForEach-Object { Write-Host "  $_" }
if ($removed.Count -gt 40) {
    Write-Host "  ... and $($removed.Count - 40) more"
}

& (Join-Path $Root "scripts\prune_backups.ps1")