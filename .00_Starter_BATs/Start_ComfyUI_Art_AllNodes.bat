@echo off
title ComfyUI Art (All Custom Nodes)
echo Starting ComfyUI Art on http://127.0.0.1:8188 with ALL custom nodes enabled.
echo.
echo WARNING: --all-custom-nodes disables the Art whitelist. Load order can silently override:
echo   - Krea2ControlLoRALoader  (comfyui-krea2-controlnet vs withheld comfyui-gguf-loader)
echo   - GGUF loaders            (UnetLoaderGGUF / CLIPLoaderGGUF and related classes)
echo   - easy positive           (audio shim vs withheld comfyui-easy-use)
echo.
echo Canonical Art launch stays on the whitelist. Use this path only for diagnosis.
echo Stop the old ComfyUI first if it is already using port 8188.
echo.
choice /C YN /N /M "Type Y to launch with ALL custom nodes, or N to cancel: "
if errorlevel 2 (
  echo Cancelled.
  exit /b 1
)
set "HUB=%~dp0.."
cd /d "%HUB%\ComfyUI-Art"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" "%HUB%\scripts\comfyui\launch.py" art --all-custom-nodes
