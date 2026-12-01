@echo off
setlocal
title Matrix seeding stack (CLI)
cd /d "D:\.000_CUI"

echo.
echo  Matrix seeding — local services (Hub retired 2026-11-30)
echo  --------------------------------------------------------
echo  ComfyUI-Art     http://127.0.0.1:8188
echo  Atlas Viewer    http://127.0.0.1:8000
echo  Pipeline CLIs   D:\.102_Chromatic_Tele\.70_NSFW_Pipeline\scripts\run_focus_matrix.py
echo.

echo Ensuring ComfyUI-Art (headless)...
"D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe" "D:\.000_CUI\.00_Starter_BATs\ensure_comfyui_art.py"
if errorlevel 1 (
  echo ensure_comfyui_art failed — try Start_ComfyUI_Art.bat
  exit /b 1
)

timeout /t 1 /nobreak >nul
start "" "http://127.0.0.1:8188"

echo.
echo  Opened ComfyUI-Art. Use Atlas Viewer and pipeline scripts for matrix work.
echo  See D:\.102_Chromatic_Tele\docs\retired\2026-11-30_matrix-seeding-hub.md and D:\.000_CUI\docs\retired\2026-12-01_lab-split.md
echo.
endlocal