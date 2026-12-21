# Install, manage, or remove the headless ComfyUI-Art (:8188) logon daemon.
# Runs as the current interactive user (no console window, no browser popup) so
# D:\ paths, CUDA context, and HF tokens match manual launches.
#
# Usage:
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Art_BootDaemon.ps1            # install/update
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Art_BootDaemon.ps1 -StartNow  # install + start now
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Art_BootDaemon.ps1 -Disable   # pause auto-start
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Art_BootDaemon.ps1 -Enable    # re-enable auto-start
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Art_BootDaemon.ps1 -Uninstall # remove task completely
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Art_BootDaemon.ps1 -Status    # show task + :8188 health

param(
    [switch]$StartNow,
    [switch]$Disable,
    [switch]$Enable,
    [switch]$Uninstall,
    [switch]$Status
)

$ErrorActionPreference = "Stop"
$TaskName = "000_CUI_ArtHeadlessDaemon"
$Root = "D:\.000_CUI"
$Py = Join-Path $Root "ComfyUI-Art\.venv\Scripts\python.exe"
if (-not (Test-Path $Py)) {
    throw "Art venv Python not found at $Py"
}
$LaunchPy = Join-Path $Root "scripts\comfyui\launch.py"
$LogDir = Join-Path $Root "ComfyUI-Art\user\logs"
$SupLog = Join-Path $LogDir "art_daemon_supervisor.log"

if ($Status) {
    $t = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($t) {
        $info = Get-ScheduledTaskInfo -TaskName $TaskName
        [pscustomobject]@{
            TaskName       = $t.TaskName
            State          = $t.State
            LastRunTime    = $info.LastRunTime
            LastTaskResult = $info.LastTaskResult
        } | Format-List
    } else {
        Write-Host "Task '$TaskName' is not installed."
    }
    & $Py $LaunchPy art --check
    exit $LASTEXITCODE
}

if ($Disable) {
    Disable-ScheduledTask -TaskName $TaskName | Out-Null
    Write-Host "Disabled: $TaskName (stop running server with .00_Starter_BATs\Stop_ComfyUI_Art.bat)"
    exit 0
}

if ($Enable) {
    Enable-ScheduledTask -TaskName $TaskName | Out-Null
    Write-Host "Enabled: $TaskName"
    exit 0
}

if ($Uninstall) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Uninstalled: $TaskName"
    } else {
        Write-Host "Task '$TaskName' was not installed."
    }
    exit 0
}

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

$Cmd = "New-Item -ItemType Directory -Path '$LogDir' -Force | Out-Null; & '$Py' '$LaunchPy' art --headless *>> '$SupLog'"
$Args = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"$Cmd`""

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $Args -WorkingDirectory $Root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Hours 0) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1)

$existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existing) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
}

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Principal $principal `
    -Settings $settings `
    -Description "Headless ComfyUI-Art (:8188) daemon on logon (no browser popup; logs to ComfyUI-Art\user\logs\art_daemon.log). Disable with -Disable or stop via Stop_ComfyUI_Art.bat." | Out-Null

Write-Host "Installed: $TaskName (AtLogOn for $env:USERDOMAIN\$env:USERNAME, hidden window)"
Write-Host "Logs:      $LogDir\art_daemon.log"
Write-Host "Disable:   .00_Starter_BATs\Install_ComfyUI_Art_BootDaemon.ps1 -Disable"
Write-Host "Stop now:  .00_Starter_BATs\Stop_ComfyUI_Art.bat"

if ($StartNow) {
    Start-ScheduledTask -TaskName $TaskName
    Write-Host "Triggered: $TaskName"
}
