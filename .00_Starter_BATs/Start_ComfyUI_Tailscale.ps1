param([ValidateSet('art', 'audio', 'studio')][string]$Profile = 'art')
# Publish the selected loopback profile to this tailnet only.
# Does not change the ComfyUI listen address and does not enable Funnel.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'ComfyUI-Art\.venv\Scripts\python.exe'
$launcher = Join-Path $root 'scripts\comfyui\launch.py'
$port = & $python $launcher $Profile --port
if ($LASTEXITCODE -ne 0 -or $port -notmatch '^\d+$') { throw 'Could not read the profile port.' }
$port = [int]$port
$tailscale = 'C:\Program Files\Tailscale\tailscale.exe'
if (-not (Test-Path -LiteralPath $tailscale)) {
    throw 'Tailscale is not installed.'
}

$listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalAddress -eq '127.0.0.1' }
if (-not $listening) {
    throw "ComfyUI $Profile is not listening on 127.0.0.1:$port."
}

$status = & $tailscale status --json | ConvertFrom-Json
if ($status.BackendState -ne 'Running') {
    Write-Output 'Tailscale is installed but this PC is not on the tailnet.'
    Write-Output 'A browser login will open. Sign in with the same account as the laptop, then run this script again.'
    & $tailscale login
    exit 1
}

& $tailscale serve --bg --yes $port
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$dns = ([string]$status.Self.DNSName).TrimEnd('.')
Write-Output ''
Write-Output "ComfyUI $Profile is on the tailnet only: https://$dns/"
Write-Output 'On the laptop, install Tailscale, sign in to the same account, and open that URL.'
Write-Output 'The Windows listener stays on 127.0.0.1. Funnel is not enabled.'
& $tailscale serve status
