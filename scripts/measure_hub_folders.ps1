# Quick size table for every top-level entry under D:\.000_CUI (for FOLDER_HUB_AUDIT.md).
param([string]$Root = "D:\.000_CUI")

Get-ChildItem $Root -Force | Where-Object { $_.Name -ne ".git" } | ForEach-Object {
    if ($_.PSIsContainer) {
        $files = Get-ChildItem $_.FullName -Recurse -File -ErrorAction SilentlyContinue
        $sum = ($files | Measure-Object -Property Length -Sum).Sum
        $cnt = $files.Count
    } else {
        $sum = $_.Length
        $cnt = 1
    }
    [PSCustomObject]@{
        Name  = $_.Name
        GB    = [math]::Round($(if ($null -eq $sum) { 0 } else { $sum }) / 1GB, 2)
        Files = $cnt
    }
} | Sort-Object GB -Descending | Format-Table -AutoSize