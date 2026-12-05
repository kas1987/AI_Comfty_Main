@echo off
title ComfyUI Art
echo Starting ComfyUI Art on http://127.0.0.1:8188
echo Stop the old ComfyUI first if it is already using port 8188.
cd /d "D:\.000_CUI\ComfyUI-Art"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" "D:\.000_CUI\scripts\comfyui\launch.py" art
