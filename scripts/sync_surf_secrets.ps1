# Sync API keys from Desktop Surf.xlsx into hub token files + Windows User env.
# Secrets stay under HuggingFace/ (gitignored) and User-level env vars.

$ErrorActionPreference = "Stop"
$SecretsScript = Join-Path $PSScriptRoot "hub_secrets.py"
$HubRoot = Split-Path -Parent $PSScriptRoot
$HfDir = Join-Path $HubRoot "HuggingFace"
# pandas/openpyxl live in the dedicated hub-scripts venv (was the global Python311 site-packages).
$PyTools = Join-Path $HubRoot 'tools\hub-scripts\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $PyTools)) { $PyTools = 'python' }

$jsonOutput = & $PyTools $SecretsScript sync --hub-root $HubRoot
if ($LASTEXITCODE -ne 0) {
    Write-Error "Nothing synced — is Surf.xlsx at $env:USERPROFILE\OneDrive\Desktop\Surf.xlsx?"
}

$syncedMap = ($jsonOutput | Out-String).Trim() | ConvertFrom-Json
$written = @()

foreach ($prop in $syncedMap.PSObject.Properties) {
    $name = $prop.Name
    $value = [string]$prop.Value
    if ([string]::IsNullOrWhiteSpace($value)) { continue }

    Set-Item -Path "Env:$name" -Value $value
    [Environment]::SetEnvironmentVariable($name, $value, "User")
    $written += $name
}

if ($written.Count -eq 0) {
    Write-Error "Nothing synced — is Surf.xlsx at $env:USERPROFILE\OneDrive\Desktop\Surf.xlsx?"
}

Write-Host ("Synced: " + ($written -join ", "))
Write-Host "Files: $HfDir\token, civitai.token, civitai.token.alt, discord.bot.token (gitignored)"
Write-Host "User env updated. New terminals (Cursor, PowerShell) pick up variables automatically."
