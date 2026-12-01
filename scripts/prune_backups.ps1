# Keep the newest N timestamped backup folders + lora-manager-ui.
param(
    [int]$KeepDated = 2
)

$root = "D:\.000_CUI\backups"
if (-not (Test-Path $root)) {
    Write-Host "No backups folder"
    exit 0
}

$dated = Get-ChildItem $root -Directory |
    Where-Object { $_.Name -match '^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}$' } |
    Sort-Object Name -Descending

$keepNames = @($dated | Select-Object -First $KeepDated | ForEach-Object { $_.Name })
$keepNames += "lora-manager-ui"

foreach ($dir in Get-ChildItem $root -Directory) {
    if ($keepNames -contains $dir.Name) {
        continue
    }
    Write-Host "Removing backup folder: $($dir.Name)"
    Remove-Item $dir.FullName -Recurse -Force
}

Write-Host "Kept: $($keepNames -join ', ')"