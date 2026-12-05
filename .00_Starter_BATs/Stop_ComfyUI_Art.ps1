param([ValidateSet('art', 'audio', 'studio')][string]$Profile = 'art')
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root 'ComfyUI-Art\.venv\Scripts\python.exe'
$launcher = Join-Path $root 'scripts\comfyui\launch.py'
& $python $launcher $Profile --stop
exit $LASTEXITCODE
