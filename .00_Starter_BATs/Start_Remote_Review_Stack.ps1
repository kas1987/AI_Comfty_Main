# Publish an already-running ComfyUI-Art session, plus Atlas Viewer, on the tailnet.
# This script does not start ComfyUI.
# Matrix Seeding Hub (:8791) retired 2026-11-30 — not started here.
# Run on the Windows desktop (not the laptop). Same tailscale account as the laptop.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Tailscale = 'C:\Program Files\Tailscale\tailscale.exe'
$PyArt = "$Root\ComfyUI-Art\.venv\Scripts\python.exe"
# Atlas Viewer API has its own venv (fastapi + uvicorn[standard]) — was previously run from
# the ad-hoc global Python311 site-packages, removed 2026-12-09.
$PyAtlasApi = 'D:\.101_Persona_Metadata_Atlas\viewer\api\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $PyAtlasApi)) { $PyAtlasApi = 'python' }

function Test-Http200([string]$Url) {
    try {
        $r = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 5
        return ($r.StatusCode -eq 200)
    } catch { return $false }
}

function Start-DetachedPython([string]$Exe, [string[]]$Argv, [string]$WorkDir, [string]$LogPath) {
    $dir = Split-Path -Parent $LogPath
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $p = Start-Process -FilePath $Exe -ArgumentList $Argv -WorkingDirectory $WorkDir `
        -WindowStyle Hidden -RedirectStandardOutput $LogPath -RedirectStandardError $LogPath -PassThru
    return $p.Id
}

Write-Host '1) ComfyUI-Art must already be running. This script does not start it.'
& $PyArt "$Root\scripts\comfyui\launch.py" art --check | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) {
    Write-Warning 'Start D:\.000_CUI\.00_Starter_BATs\Start_ComfyUI_Art.bat, then run this script again.'
    exit 1
}
$ArtPort = & $PyArt "$Root\scripts\comfyui\launch.py" art --port
if ($LASTEXITCODE -ne 0 -or $ArtPort -notmatch '^\d+$') { throw 'Could not read the Art profile port.' }

Write-Host '2) Atlas Viewer :8000...'
if (-not (Test-Http200 'http://127.0.0.1:8000/api/health')) {
    $log = 'D:\.101_Persona_Metadata_Atlas\viewer\api\atlas_viewer_headless.log'
    $atlasPid = Start-DetachedPython $PyAtlasApi @('-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000') `
        'D:\.101_Persona_Metadata_Atlas\viewer\api' $log
    $deadline = (Get-Date).AddSeconds(30)
    while ((Get-Date) -lt $deadline) {
        if (Test-Http200 'http://127.0.0.1:8000/api/health') { break }
        Start-Sleep -Seconds 2
    }
    if (-not (Test-Http200 'http://127.0.0.1:8000/api/health')) {
        Write-Warning "Atlas Viewer did not answer on :8000 within 30s (pid $atlasPid, log $log)"
    } else {
        Write-Host "Atlas Viewer started (pid $atlasPid)"
    }
} else {
    Write-Host 'Atlas Viewer already running.'
}

$pub = $null
if (Test-Path -LiteralPath $Tailscale) {
    Write-Host '3) Tailscale (tailnet only)...'
    $pubJson = & $PyArt "$Root\scripts\comfyui\remote.py" --port $ArtPort --atlas-port 8000
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'Tailscale publish failed; check Tailscale login/status.'
    } else {
        $pub = ($pubJson | Out-String) | ConvertFrom-Json
        & $Tailscale serve status
    }
} else {
    Write-Warning 'Tailscale not installed; services are localhost-only.'
}

Write-Host ''
Write-Host 'From laptop (same tailnet):'
if ($pub -and $pub.comfy_url) {
    Write-Host "  ComfyUI    $($pub.comfy_url)"
    Write-Host "  Atlas      $($pub.atlas_url)"
} else {
    Write-Host '  Use tailscale serve status for machine DNS and ports 8188 (https /), 8000 (http).'
}
Write-Host ''
Write-Host 'Pipeline matrix work: run_focus_matrix.py on the desktop (no :8791 Hub).'
Write-Host 'SSH to desktop is only needed to start/stop this stack; browsing uses the URLs above.'
