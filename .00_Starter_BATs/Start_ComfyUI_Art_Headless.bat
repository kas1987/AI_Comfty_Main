@echo off
title ComfyUI Art headless
echo Ensuring ComfyUI Art on http://127.0.0.1:8188 with no browser.
echo If it is already up, this leaves that process alone.
cd /d "D:\.000_CUI\ComfyUI-Art"
".venv\Scripts\python.exe" "D:\.000_CUI\.00_Starter_BATs\ensure_comfyui_art.py" %*
