@echo off
title ComfyUI Art
rem Sign-in launcher. The shared ensure operation checks the profile and admission.
timeout /t 20 /nobreak >nul
call "%~dp0Start_ComfyUI_Art_Headless.bat"
exit /b %ERRORLEVEL%
