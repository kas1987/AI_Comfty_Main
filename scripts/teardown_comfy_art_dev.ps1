# Remove ComfyUI-Art-Dev worktree without following junctions into production Art.
# Recreate later: .00_Starter_BATs\Setup_ComfyUI_Art_Dev.ps1
$ErrorActionPreference = "Stop"
$Art = "D:\.000_CUI\ComfyUI-Art"
$Dev = "D:\.000_CUI\ComfyUI-Art-Dev"

if (-not (Test-Path $Dev)) {
    Write-Host "ComfyUI-Art-Dev already absent"
    exit 0
}

function Remove-ReparseChildren {
    param([string]$Root)
    foreach ($child in Get-ChildItem $Root -Force -ErrorAction SilentlyContinue) {
        $item = Get-Item $child.FullName -Force
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
            Remove-Item $child.FullName -Force -Recurse
            Write-Host "Removed junction/symlink: $($child.Name)"
        }
    }
}

# Drop junctions first so a folder delete cannot walk into ComfyUI-Art.
Remove-ReparseChildren (Join-Path $Dev "models")
Remove-ReparseChildren (Join-Path $Dev "custom_nodes")

if (Test-Path (Join-Path $Dev ".git")) {
    try {
        git -C $Art worktree remove --force $Dev 2>&1 | Write-Host
    } catch {
        Write-Warning "worktree remove failed; continuing with folder delete"
    }
}

if (Test-Path $Dev) {
    Remove-Item $Dev -Recurse -Force
    Write-Host "Removed $Dev"
}

Write-Host "Art Dev torn down. Production Art (:8188) and Audio (:8187) unchanged."