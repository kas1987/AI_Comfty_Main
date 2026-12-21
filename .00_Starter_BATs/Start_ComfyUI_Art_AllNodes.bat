@echo off
title ComfyUI Art (All Custom Nodes)
echo Starting ComfyUI Art on http://127.0.0.1:8188 with ALL custom nodes enabled.
echo Stop the old ComfyUI first if it is already using port 8188.
set "HUB=%~dp0.."
cd /d "%HUB%\ComfyUI-Art"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" "%HUB%\scripts\comfyui\launch.py" art --all-custom-nodes
