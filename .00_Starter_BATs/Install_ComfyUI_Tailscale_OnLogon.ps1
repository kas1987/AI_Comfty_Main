# Re-publish ComfyUI (:8188) to Tailscale Serve after desktop logon (tailnet HTTPS path).
# Serve config usually persists, but Windows/Tailscale updates can clear it; this is idempotent.
#
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Tailscale_OnLogon.ps1
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Tailscale_OnLogon.ps1 -Uninstall
#   pwsh -File .00_Starter_BATs\Install_ComfyUI_Tailscale_OnLogon.ps1 -RunNow

param(
    [switch]$Uninstall,
    [switch]$RunNow
)

$ErrorActionPreference = 'Stop'
$TaskName = '000_CUI_TailscaleComfyPublish'
$Root = 'D:\.000_CUI'
$PublishScript = Join-Path $Root '.00_Starter_BATs\Publish_ComfyUI_Tailscale_OnLogon.ps1'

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

if (-not (Test-Path -LiteralPath $PublishScript)) {
    throw "Missing helper script: $PublishScript"
}

$Cmd = "& '$PublishScript'"
$Args = "-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"$Cmd`""

$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $Args -WorkingDirectory $Root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$trigger.Delay = 'PT3M'
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 10)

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
    -Description 'Republish ComfyUI-Art (127.0.0.1:8188) via tailscale serve after logon (tailnet HTTPS).' | Out-Null

Write-Host "Installed: $TaskName (AtLogOn + 3m delay for $env:USERDOMAIN\$env:USERNAME)"
Write-Host "Runs:      $PublishScript"

if ($RunNow) {
    & $PublishScript
}