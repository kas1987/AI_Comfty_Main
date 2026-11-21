# Publish ComfyUI-Art (127.0.0.1:8188) to this tailnet only.
# Does not change the ComfyUI listen address and does not enable Funnel.
$ErrorActionPreference = 'Stop'
$tailscale = 'C:\Program Files\Tailscale\tailscale.exe'
if (-not (Test-Path -LiteralPath $tailscale)) {
    throw 'Tailscale is not installed.'
}

$listening = Get-NetTCPConnection -LocalPort 8188 -State Listen -ErrorAction SilentlyContinue |
    Where-Object { $_.LocalAddress -eq '127.0.0.1' }
if (-not $listening) {
    throw 'ComfyUI-Art is not listening on 127.0.0.1:8188. Start Start_ComfyUI_Art.bat first.'
}

$status = & $tailscale status --json | ConvertFrom-Json
if ($status.BackendState -ne 'Running') {
    Write-Output 'Tailscale is installed but this PC is not on the tailnet.'
    Write-Output 'A browser login will open. Sign in with the same account as the laptop, then run this script again.'
    & $tailscale login
    exit 1
}

& $tailscale serve --bg --yes 8188
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$dns = ([string]$status.Self.DNSName).TrimEnd('.')
Write-Output ''
Write-Output "ComfyUI-Art is on the tailnet only: https://$dns/"
Write-Output 'On the laptop, install Tailscale, sign in to the same account, and open that URL.'
Write-Output 'The Windows listener stays on 127.0.0.1. Funnel is not enabled.'
& $tailscale serve status
