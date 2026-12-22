# Verify laptop -> desktop ComfyUI over Tailscale Serve (run on KS-Lap or any tailnet client).
param(
    [string]$DesktopPeer = 'kspc',
    [double]$TimeoutSec = 20
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root 'ComfyUI-Art\.venv\Scripts\python.exe'
$RemotePy = Join-Path $Root 'scripts\comfyui\remote.py'
$Tailscale = 'C:\Program Files\Tailscale\tailscale.exe'

if (-not (Test-Path -LiteralPath $Py)) {
    throw "Art venv Python not found at $Py"
}
if (-not (Test-Path -LiteralPath $Tailscale)) {
    throw 'Tailscale is not installed on this PC.'
}

Write-Host "1) Tailscale status..."
& $Tailscale status
$backend = (& $Tailscale status --json | ConvertFrom-Json).BackendState
if ($backend -ne 'Running') {
    throw "Tailscale is not connected (BackendState=$backend). Sign in with the same account as the desktop."
}

Write-Host ''
Write-Host "2) Ping desktop peer $DesktopPeer..."
& $Tailscale ping $DesktopPeer
if ($LASTEXITCODE -ne 0) {
    throw "Cannot reach $DesktopPeer on the tailnet."
}

Write-Host ''
Write-Host '3) Resolve HTTPS Comfy URL (Tailscale Serve on desktop)...'
$ComfyUrl = & $Py $RemotePy --resolve-peer $DesktopPeer
if ($LASTEXITCODE -ne 0 -or -not $ComfyUrl) {
    throw "Could not resolve Comfy URL for peer $DesktopPeer."
}
$ComfyUrl = ($ComfyUrl | Out-String).Trim()
Write-Host "   $ComfyUrl"

Write-Host ''
Write-Host '4) Probe HTTP + WebSocket...'
$probeJson = & $Py $RemotePy --check-url $ComfyUrl --timeout $TimeoutSec
$code = $LASTEXITCODE
$probeJson | Write-Host
if ($code -ne 0) {
    Write-Host ''
    Write-Host 'If HTTP failed: on the desktop, start Art (.00_Starter_BATs\Start_ComfyUI_Art.bat or the logon daemon),'
    Write-Host 'then run .00_Starter_BATs\Start_ComfyUI_Tailscale.ps1 (or Start_Remote_Review_Stack.ps1).'
    Write-Host 'Do not use http://<tailnet-ip>:8188 — ComfyUI listens on 127.0.0.1 only; use the HTTPS URL above.'
    exit $code
}

Write-Host ''
Write-Host "OK — open $ComfyUrl on this laptop while Tailscale stays connected."