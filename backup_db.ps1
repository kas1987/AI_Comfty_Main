# Backup legacy models.db (+ optional Art library sqlite) for session end.
# GameArt findings SoT: ComfyUI-Art\library\ — not this DB.

$timestamp = Get-Date -Format "yyyy-MM-dd_HH-mm"
$dest = "D:\.000_CUI\backups\$timestamp"
New-Item -ItemType Directory -Path $dest -Force | Out-Null

# Metadata-lab SQLite DBs moved on 2026-12-01 and are backed up by D:\.102_Chromatic_Tele\scripts\backup_lab_dbs.ps1.
$sources = @(
    "D:\.000_CUI\models.db",
    "D:\.000_CUI\ComfyUI-Art\library\checkpoint_library.sqlite",
    "D:\.000_CUI\Models\model_compatibility.db",
    "D:\.000_CUI\Models\checkpoint_cards.sqlite"
)

$copied = 0
foreach ($source in $sources) {
    if (-not (Test-Path $source)) {
        Write-Warning "Skip missing: $source"
        continue
    }
    $name = Split-Path $source -Leaf
    Copy-Item -Path $source -Destination (Join-Path $dest $name) -Force
    Write-Host "Backed up $name -> $dest\$name"
    $copied++
}

if ($copied -eq 0) {
    Write-Warning "Nothing backed up"
    exit 0
}

$prune = Join-Path $PSScriptRoot "scripts\prune_backups.ps1"
if (Test-Path $prune) {
    & $prune
}

