@echo off
title Weekly hub maintenance — D:\.000_AI
powershell -NoProfile -ExecutionPolicy Bypass -File "D:\.000_AI\scripts\weekly_hub_maintenance.ps1"
echo Log: D:\.000_AI\logs\weekly_hub_maintenance.log
pause