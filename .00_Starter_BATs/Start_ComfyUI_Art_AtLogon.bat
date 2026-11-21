@echo off
title ComfyUI Art
rem Sign-in launcher. Waits for the desktop, then starts ComfyUI only if port 8188 is free.
timeout /t 20 /nobreak >nul
powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8188 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"
if %ERRORLEVEL%==0 exit /b 0
call "%~dp0Start_ComfyUI_Art_Headless.bat"
