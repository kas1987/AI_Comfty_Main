# Ensure Comfy (headless), Atlas Viewer, and tailnet access for laptop SSH + browser.
# Matrix Seeding Hub (:8791) retired 2026-11-30 — not started here.
# Run on the Windows desktop (not the laptop). Same tailscale account as the laptop.
$ErrorActionPreference = 'Stop'
$Root = 'D:\.000_CUI'
$Tailscale = 'C:\Program Files\Tailscale\tailscale.exe'
$PyArt = "$Root\ComfyUI-Art\.venv\Scripts\python.exe"
$Py311 = 'C:\Users\kas41\AppData\Local\Programs\Python\Python311\python.exe'
if (-not (Test-Path -LiteralPath $Py311)) { $Py311 = 'python' }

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

Write-Host '1) ComfyUI-Art (headless, no browser)...'
& $PyArt "$Root\.00_Starter_BATs\ensure_comfyui_art.py" | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) {
    $ensureExit = $LASTEXITCODE
    Write-Warning "ComfyUI-Art ensure failed with exit code $ensureExit; remote review was not started."
    exit $ensureExit
}
$ArtPort = & $PyArt "$Root\scripts\comfyui\launch.py" art --port
if ($LASTEXITCODE -ne 0 -or $ArtPort -notmatch '^\d+$') { throw 'Could not read the Art profile port.' }

Write-Host '2) Atlas Viewer :8000...'
if (-not (Test-Http200 'http://127.0.0.1:8000/api/health')) {
    $log = 'D:\.101_Persona_Metadata_Atlas\viewer\api\atlas_viewer_headless.log'
    $atlasPid = Start-DetachedPython $Py311 @('-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8000') `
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

if (Test-Path -LiteralPath $Tailscale) {
    Write-Host '3) Tailscale (tailnet only)...'
    & $Tailscale serve --bg --yes $ArtPort | Out-String | Write-Host
    & $Tailscale serve --bg --yes --tcp=8000 tcp://127.0.0.1:8000 | Out-String | Write-Host
    & $Tailscale serve status
} else {
    Write-Warning 'Tailscale not installed; services are localhost-only.'
}

$dns = ''
if (Test-Path -LiteralPath $Tailscale) {
    $st = & $Tailscale status --json 2>$null | ConvertFrom-Json
    if ($st.Self.DNSName) { $dns = ([string]$st.Self.DNSName).TrimEnd('.') }
}
Write-Host ''
Write-Host 'From laptop (same tailnet):'
if ($dns) {
    Write-Host "  ComfyUI    https://$dns/"
    Write-Host "  Atlas      http://${dns}:8000/"
} else {
    Write-Host '  Use tailscale serve status for machine DNS and ports 8188 (https /), 8000 (http).'
}
Write-Host ''
Write-Host 'Pipeline matrix work: run_focus_matrix.py on the desktop (no :8791 Hub).'
Write-Host 'SSH to desktop is only needed to start/stop this stack; browsing uses the URLs above.'
