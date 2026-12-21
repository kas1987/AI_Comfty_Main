@echo off
setlocal
set "ROOT=D:\.000_CUI"
set "PY=%ROOT%\ComfyUI-Art\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"
if not exist "%ROOT%\ComfyUI-Art\user\logs" mkdir "%ROOT%\ComfyUI-Art\user\logs"
start "" /b "%PY%" "%ROOT%\scripts\comfyui\launch.py" art --headless >> "%ROOT%\ComfyUI-Art\user\logs\art_daemon_supervisor.log" 2>&1
echo Started ComfyUI-Art headless daemon (logs: %ROOT%\ComfyUI-Art\user\logs\art_daemon.log).
echo Check readiness: python "%ROOT%\scripts\comfyui\launch.py" art --check
echo Stop safely:     "%ROOT%\.00_Starter_BATs\Stop_ComfyUI_Art.bat"
endlocal
