# Weekly D:\.000_CUI hub maintenance — regenerable junk, backup retention, knowledge + HF guards.
# Manual: .00_Starter_BATs\Run_Weekly_Hub_Maintenance.bat
# Schedule: .00_Starter_BATs\Install_Weekly_Hub_Maintenance.ps1
$ErrorActionPreference = "Continue"
$Root = "D:\.000_CUI"
$LogDir = Join-Path $Root "logs"
$LogFile = Join-Path $LogDir "weekly_hub_maintenance.log"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

function Log([string]$msg) {
    $stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$stamp] $msg"
    Add-Content -Path $LogFile -Value $line -Encoding utf8
    Write-Host $line
}

Log "=== weekly_hub_maintenance start ==="

Set-Location $Root

Log "--- measure_hub_folders ---"
& (Join-Path $Root "scripts\measure_hub_folders.ps1") *>&1 | ForEach-Object { Log $_ }

Log "--- prune_hub_caches ---"
& (Join-Path $Root "scripts\prune_hub_caches.ps1") *>&1 | ForEach-Object { Log $_ }

$hfBan = Join-Path $Root "HuggingFace\models--krea--Krea-2-Raw"
if (Test-Path $hfBan) {
    Log "ERROR: banned HF cache present: $hfBan — delete and see docs/HF_CACHE.md"
}
else {
    Log "OK: no krea/Krea-2-Raw HF cache dir"
}

$py = Join-Path $Root 'tools\hub-scripts\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) {
    $py = "python"
}

Log "--- check_knowledge ---"
& $py (Join-Path $Root "scripts\check_knowledge.py") *>&1 | ForEach-Object { Log $_ }
$knExit = $LASTEXITCODE
if ($knExit -ne 0) {
    Log "WARN: check_knowledge exited $knExit (may be pre-existing link warnings)"
}

if (Get-Command hf -ErrorAction SilentlyContinue) {
    # huggingface_hub 1.x CLI: `cache scan` no longer exists; `cache list` is the read-only scan.
    Log "--- hf cache list ---"
    hf cache list *>&1 | ForEach-Object { Log $_ }
}

Log "=== weekly_hub_maintenance end ==="