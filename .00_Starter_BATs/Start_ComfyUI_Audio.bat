@echo off
title ComfyUI Audio
echo Starting ComfyUI Audio on http://127.0.0.1:8187
echo Stop ComfyUI Art (:8188), Studio (:8190), and TTS\Start_XTTS.bat before this.
echo Voice, music, and lipsync only. Image generation stays on Start_ComfyUI_Art.bat.
echo Cookbooks: D:\.102_Chromatic_Tele\.75_Manual_Analysis\cookbooks\audio\
cd /d "D:\.000_AI\ComfyUI-Art"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
if not exist "D:\.000_AI_Studio_Lib\media\.02_Audio" mkdir "D:\.000_AI_Studio_Lib\media\.02_Audio"
".venv\Scripts\python.exe" main.py --listen 127.0.0.1 --port 8187 --auto-launch --enable-manager --output-directory "D:\.000_AI_Studio_Lib\media\.02_Audio" --disable-all-custom-nodes --whitelist-custom-nodes ComfyUI-Pixaroma ComfyUI-Qwen-TTS ComfyUI-PixaromaAudioShims ComfyUI-LatentSyncWrapper ComfyUI-DeepExtract
