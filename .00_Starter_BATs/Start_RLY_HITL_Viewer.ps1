# Forward the RLY HITL viewer to the sibling Veil RLY checkout.
# Compatible with Windows PowerShell 5.1 and PowerShell 7.

param(
    [switch]$ResolveOnly,
    [ValidateRange(1, 3600)]
    [int]$HealthTimeoutSec = 180
)

$ErrorActionPreference = "Stop"
$Hub = Split-Path -Parent $PSScriptRoot
$Parent = Split-Path -Parent $Hub

if (-not [string]::IsNullOrWhiteSpace($env:VEIL_RLY_ROOT)) {
    $VeilRoot = $env:VEIL_RLY_ROOT.Trim()
}
else {
    $VeilRoot = Join-Path $Parent ".135_Veil_RLY"
}

$Launcher = Join-Path $VeilRoot "launchers\Start_RLY_HITL_Viewer.ps1"
if (-not (Test-Path -LiteralPath $Launcher)) {
    throw "Veil HITL launcher not found: $Launcher. Set VEIL_RLY_ROOT to the Veil RLY checkout."
}

$forward = @{}
if ($ResolveOnly) {
    $forward["ResolveOnly"] = $true
}
if ($PSBoundParameters.ContainsKey("HealthTimeoutSec")) {
    $forward["HealthTimeoutSec"] = $HealthTimeoutSec
}

& $Launcher @forward @args
