# Register a weekly Windows scheduled task (default: Sunday 03:00 local).
param(
    [ValidateSet("Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")]
    [string]$Day = "Sunday",
    [string]$At = "03:00"
)

$TaskName = "000_AI_WeeklyHubMaintenance"
$Script = "D:\.000_CUI\scripts\weekly_hub_maintenance.ps1"
$Args = "-NoProfile -ExecutionPolicy Bypass -File `"$Script`""

$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument $Args -WorkingDirectory "D:\.000_CUI"
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek $Day -At $At
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

$existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existing) {
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
}

Register-ScheduledTask -TaskName $TaskName -Action $action -Trigger $trigger -Settings $settings `
    -Description "D:\.000_CUI weekly prune (caches/backups) + check_knowledge + HF ban probe. See docs/WEEKLY_MAINTENANCE.md."

Write-Host "Registered: $TaskName — $Day at $At"
Write-Host "Run now: .00_Starter_BATs\Run_Weekly_Hub_Maintenance.bat"