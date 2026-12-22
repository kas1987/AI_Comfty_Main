# Weekly D:\.000_CUI hub maintenance — regenerable junk, backup retention, knowledge + HF guards.
# Manual: .00_Starter_BATs\Run_Weekly_Hub_Maintenance.bat
# Schedule: .00_Starter_BATs\Install_Weekly_Hub_Maintenance.ps1
$ErrorActionPreference = "Continue"
$Root = "D:\.000_CUI"
$LogDir = Join-Path $Root "logs"
$LogFile = Join-Path $LogDir "weekly_hub_maintenance.log"
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

function Log([string]$msg) {
    $stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$stamp] $msg"
    Add-Content -Path $LogFile -Value $line -Encoding utf8
    Write-Host $line
}

Log "=== weekly_hub_maintenance start ==="

Set-Location $Root

Log "--- measure_hub_folders ---"
& (Join-Path $Root "scripts\measure_hub_folders.ps1") *>&1 | ForEach-Object { Log $_ }

Log "--- prune_hub_caches ---"
& (Join-Path $Root "scripts\prune_hub_caches.ps1") *>&1 | ForEach-Object { Log $_ }

$hfBan = Join-Path $Root "HuggingFace\models--krea--Krea-2-Raw"
if (Test-Path $hfBan) {
    Log "ERROR: banned HF cache present: $hfBan — delete and see docs/HF_CACHE.md"
}
else {
    Log "OK: no krea/Krea-2-Raw HF cache dir"
}

$py = Join-Path $Root 'tools\hub-scripts\.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $py)) {
    $py = "python"
}

Log "--- check_knowledge ---"
& $py (Join-Path $Root "scripts\check_knowledge.py") *>&1 | ForEach-Object { Log $_ }
$knExit = $LASTEXITCODE
if ($knExit -ne 0) {
    Log "WARN: check_knowledge exited $knExit (may be pre-existing link warnings)"
}

function Test-LoadImagePlateOnly {
    param([string[]]$Lines)
    # Exact workflow and plate pairs documented in docs/WORKFLOW_LIBRARY.md.
    $demoPlates = @{
        'workflows/Bench/Krea2_Extras/Cyberpunk_Hair_PastelSplit_Krea2Edit.json' = 'kendra_g1578_010_src.jpg'
        'workflows/Bench/Krea2_Extras/Lusty Keep Latent.json' = 'pigeon_src.png'
        'workflows/Bench/Pixaroma_Krea2/Many Prompts in One Run/4. One Image, Many Edits.json' = 'Bunny.jpg'
    }
    $demoPlate = $null
    $foundDemoError = $false
    foreach ($line in $Lines) {
        if ($line -match '^\s*\[(BROKEN|STALE|WARN)\]\s+(.+)$') {
            $demoPlate = $null
            if ($Matches[1] -eq 'BROKEN') {
                $wfKey = ($Matches[2].Trim()) -replace '\\', '/'
                $demoPlate = $demoPlates[$wfKey]
                if (-not $demoPlate) {
                    return $false
                }
            }
            continue
        }
        if ($line -notmatch '^\s*XX\s+') {
            continue
        }
        if (-not $demoPlate -or
            $line -notmatch '^\s*XX\s+LoadImage#\d+\s+image:\s+value not offered -- (.+)$' -or
            $Matches[1] -ne $demoPlate) {
            return $false
        }
        $foundDemoError = $true
    }
    return $foundDemoError
}

function Invoke-LoggedPython {
    param(
        [string]$Label,
        [string[]]$ArgumentList
    )
    Log "--- $Label ---"
    $captured = New-Object System.Collections.Generic.List[string]
    & $py @ArgumentList *>&1 | ForEach-Object {
        $text = "$_"
        $captured.Add($text)
        Log $text
    }
    return @{
        ExitCode = $LASTEXITCODE
        Lines    = @($captured)
    }
}

$adr = Invoke-LoggedPython -Label "audit_adrs --strict" -ArgumentList @(
    (Join-Path $Root "scripts\audit_adrs.py"),
    "--strict"
)
if ($adr.ExitCode -ne 0) {
    Log "WARN: audit_adrs --strict exited $($adr.ExitCode)"
}
else {
    Log "OK: audit_adrs --strict exited 0 (Proposed warnings are not a hard fail)"
}

$objectInfoUrl = "http://127.0.0.1:8188/object_info"
$wfOffline = $false
try {
    $probe = Invoke-WebRequest -Uri $objectInfoUrl -UseBasicParsing -TimeoutSec 30
    if ($probe.StatusCode -ne 200) {
        $wfOffline = $true
    }
}
catch {
    $wfOffline = $true
}

$wfFlags = @()
if ($wfOffline) {
    $wfFlags += "--offline"
    $cachePath = Join-Path $Root "scripts\artifacts\comfy_object_info.json"
    if (Test-Path -LiteralPath $cachePath) {
        $ageH = ((Get-Date) - (Get-Item -LiteralPath $cachePath).LastWriteTime).TotalHours
        Log ("INFO: {0} unreachable; workflow audit using --offline (cache age {1:N1}h)" -f $objectInfoUrl, $ageH)
    }
    else {
        Log "WARN: $objectInfoUrl unreachable and no cached object_info at scripts\artifacts\comfy_object_info.json"
    }
}
else {
    Log "OK: $objectInfoUrl reachable; live workflow audit"
}

$wfScript = Join-Path $Root "scripts\audit_workflows.py"
$prodArgs = @($wfScript) + $wfFlags + @("--production", "--only-broken")
$prod = Invoke-LoggedPython -Label "audit_workflows --production --only-broken" -ArgumentList $prodArgs
if ($prod.ExitCode -eq 0) {
    Log "OK: production workflow audit exited 0"
}
elseif ($prod.ExitCode -eq 1 -and (Test-LoadImagePlateOnly -Lines $prod.Lines)) {
    Log "INFO: production workflow audit missing LoadImage demo plates (informational; not a weekly failure)"
}
else {
    Log "WARN: audit_workflows --production --only-broken exited $($prod.ExitCode)"
}

$tmplArgs = @($wfScript) + $wfFlags + @("--templates")
$tmpl = Invoke-LoggedPython -Label "audit_workflows --templates" -ArgumentList $tmplArgs
if ($tmpl.ExitCode -eq 0) {
    Log "OK: template workflow audit exited 0"
}
elseif ($tmpl.ExitCode -eq 1 -and (Test-LoadImagePlateOnly -Lines $tmpl.Lines)) {
    Log "INFO: template workflow audit missing LoadImage demo plates (informational; not a weekly failure)"
}
else {
    Log "WARN: audit_workflows --templates exited $($tmpl.ExitCode)"
}

$allow = Invoke-LoggedPython -Label "audit_comfy_allowlist --json" -ArgumentList @(
    (Join-Path $Root "scripts\audit_comfy_allowlist.py"),
    "--json"
)
if ($allow.ExitCode -ne 0) {
    Log "WARN: audit_comfy_allowlist --json exited $($allow.ExitCode)"
}
else {
    Log "OK: audit_comfy_allowlist --json exited 0"
}

if (Get-Command hf -ErrorAction SilentlyContinue) {
    # huggingface_hub 1.x CLI: `cache scan` no longer exists; `cache list` is the read-only scan.
    Log "--- hf cache list ---"
    hf cache list *>&1 | ForEach-Object { Log $_ }
}

Log "=== weekly_hub_maintenance end ==="
