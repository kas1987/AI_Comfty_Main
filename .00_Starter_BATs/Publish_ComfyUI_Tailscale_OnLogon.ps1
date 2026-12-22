# Helper: wait for loopback ComfyUI, then idempotently republish Tailscale Serve.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Py = Join-Path $Root 'ComfyUI-Art\.venv\Scripts\python.exe'
$RemotePy = Join-Path $Root 'scripts\comfyui\remote.py'
$LaunchPy = Join-Path $Root 'scripts\comfyui\launch.py'
$LogDir = Join-Path $Root 'ComfyUI-Art\user\logs'
$LogPath = Join-Path $LogDir 'tailscale_comfy_publish.log'

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

function Log([string]$Msg) {
    $line = "{0}  {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Msg
    Add-Content -LiteralPath $LogPath -Value $line
}

Log 'publish job started'
$port = & $Py $LaunchPy art --port
if ($LASTEXITCODE -ne 0 -or $port -notmatch '^\d+$') {
    Log "could not read art port (exit $LASTEXITCODE)"
    exit 1
}
$port = [int]$port

$deadline = (Get-Date).AddMinutes(8)
$listening = $false
while ((Get-Date) -lt $deadline) {
    $conn = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
        Where-Object { $_.LocalAddress -eq '127.0.0.1' }
    if ($conn) {
        $listening = $true
        break
    }
    Start-Sleep -Seconds 15
}

if (-not $listening) {
    Log "ComfyUI art not listening on 127.0.0.1:$port before deadline"
    exit 1
}

$pubJson = & $Py $RemotePy --port $port 2>&1 | Out-String
Add-Content -LiteralPath $LogPath -Value $pubJson.TrimEnd()
if ($LASTEXITCODE -ne 0) {
    Log "tailscale publish failed (exit $LASTEXITCODE)"
    exit $LASTEXITCODE
}

Log 'publish job finished ok'
exit 0