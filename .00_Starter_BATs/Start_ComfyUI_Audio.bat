@echo off
title ComfyUI Audio
echo Starting ComfyUI Audio on http://127.0.0.1:8187
echo Stop ComfyUI Art (:8188), Studio (:8190), and TTS\Start_XTTS.bat before this.
echo Voice, music, and lipsync only. Image generation stays on Start_ComfyUI_Art.bat.
echo Cookbooks: D:\.102_Chromatic_Tele\.75_Manual_Analysis\cookbooks\audio\
cd /d "D:\.000_CUI\ComfyUI-Art"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" "D:\.000_CUI\scripts\comfyui\launch.py" audio
