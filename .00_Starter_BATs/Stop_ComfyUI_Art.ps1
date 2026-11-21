$procs = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -match '--port 8188' }
if (-not $procs) {
    Write-Host "ComfyUI Art is not running."
    exit 0
}
foreach ($proc in $procs) {
    Write-Host "Stopping $($proc.ProcessId)"
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
}
Write-Host "ComfyUI Art is stopped. The GPU is free."
