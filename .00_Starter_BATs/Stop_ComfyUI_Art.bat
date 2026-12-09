@echo off
title Stop ComfyUI Art
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0Stop_ComfyUI_Art.ps1"
echo.
echo Start it again with Start_ComfyUI_Art.bat. Sign-in does not start it.
pause
