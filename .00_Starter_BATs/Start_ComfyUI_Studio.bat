@echo off
setlocal
title ComfyUI Curation Studio
REM Flags stay in the Studio launcher. This file only starts that profile.
set "STUDIO_BAT=D:\.000_AI_Studio_Lib\launchers\Start_ComfyUI_Studio.bat"
if not exist "%STUDIO_BAT%" (
  echo Studio launcher was not found:
  echo   %STUDIO_BAT%
  pause
  exit /b 1
)
call "%STUDIO_BAT%"
if errorlevel 1 pause
endlocal
