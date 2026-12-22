# Start the local RLY HITL profile viewer.
# Rust API on :8788, Vite UI on :5174.

$ErrorActionPreference = "Stop"
$Hub = Split-Path -Parent $PSScriptRoot
$App = Join-Path $Hub "apps\rly-hitl"

if (-not (Test-Path (Join-Path $App "node_modules"))) {
    Push-Location $App
    npm install
    Pop-Location
}

Start-Process -FilePath "cargo" -ArgumentList @("run", "--manifest-path", (Join-Path $App "server\Cargo.toml")) -WorkingDirectory $App
Start-Sleep -Seconds 2
Start-Process -FilePath "npm" -ArgumentList @("run", "dev") -WorkingDirectory $App
Start-Process "http://127.0.0.1:5174"
