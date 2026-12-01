@echo off
title Weekly hub maintenance — D:\.000_CUI
powershell -NoProfile -ExecutionPolicy Bypass -File "D:\.000_CUI\scripts\weekly_hub_maintenance.ps1"
echo Log: D:\.000_CUI\logs\weekly_hub_maintenance.log
pause