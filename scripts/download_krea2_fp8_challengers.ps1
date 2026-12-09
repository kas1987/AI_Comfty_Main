# Thin launcher for scripts/weights_fetch.py (Krea-2 FP8 challenger queue).
# Per docs/HF_CACHE.md: local_dir under Models\ — never krea/Krea-2-Raw.
param(
    [int]$MaxItems = 0  # 0 = full queue; 1 = Ronin only, etc.
)

$ErrorActionPreference = "Stop"
$HubRoot = Split-Path -Parent $PSScriptRoot
$WeightsFetch = Join-Path $PSScriptRoot "weights_fetch.py"

Push-Location $HubRoot
try {
    & python $WeightsFetch --max-items $MaxItems
    exit $LASTEXITCODE
}
finally {
    Pop-Location
}
