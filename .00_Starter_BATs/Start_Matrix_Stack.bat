@echo off
setlocal
title Matrix Seeding stack
cd /d "D:\.000_AI"

echo.
echo  Matrix Seeding — local services
echo  --------------------------------
echo  ComfyUI-Art     http://127.0.0.1:8188
echo  Hub (cockpit)   http://127.0.0.1:8791
echo  Reviewer        http://127.0.0.1:8791/reviewer/  ^(or Vite :5179^)
echo.

REM 1) Hub — API, Runs, Ensure Comfy, Reviewer static or redirect
start "Matrix Seeding Hub :8791" cmd /k "cd /d D:\.000_AI\.70_NSFW_Pipeline && python scripts\matrix_seed_hub.py serve --port 8791 --no-open"

REM Give Hub a moment, then ask it to ensure Comfy (same args as Start_ComfyUI_Art.bat)
timeout /t 2 /nobreak >nul
powershell -NoProfile -Command ^
  "try { Invoke-RestMethod -Uri http://127.0.0.1:8791/api/comfy/ensure -Method POST -ContentType 'application/json' -Body '{\"timeout_seconds\":180,\"spawn\":true}' -TimeoutSec 200 | ConvertTo-Json -Compress } catch { Write-Host $_.Exception.Message; exit 1 }"
if errorlevel 1 (
  echo Hub ensure failed — starting ComfyUI-Art directly...
  start "ComfyUI Art :8188" "D:\.000_AI\.00_Starter_BATs\Start_ComfyUI_Art.bat"
)

REM 2) Reviewer — prefer built /reviewer/; else Vite dev on :5179
if exist "D:\.000_AI\.70_NSFW_Pipeline\tools\matrix-reviewer\dist\index.html" (
  echo Reviewer: using Hub /reviewer/ ^(dist present^)
) else (
  echo Reviewer dist missing — starting Vite on :5179
  start "Matrix Reviewer :5179" cmd /k "cd /d D:\.000_AI\.70_NSFW_Pipeline\tools\matrix-reviewer && if not exist node_modules npm install && npm run dev"
)

timeout /t 1 /nobreak >nul
start "" "http://127.0.0.1:8791/?pane=runs"
start "" "http://127.0.0.1:8791/reviewer/"

echo.
echo  Opened Hub Runs + Reviewer. Keep the Hub window open.
echo  Comfy can also be started alone via Start_ComfyUI_Art.bat
echo.
endlocal
