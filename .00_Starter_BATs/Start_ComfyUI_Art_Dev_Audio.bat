@echo off
title ComfyUI Art Dev Audio
echo Starting Art Dev Audio on http://127.0.0.1:8186
echo Art Dev worktree, audio whitelist only. Image Art Dev stays on port 8189.
echo Stop Art (:8188), Art Dev images (:8189), production Audio (:8187), Studio (:8190), and XTTS first.
echo This 4070 runs one ComfyUI session.
echo Process: .75_Manual_Analysis\cookbooks\audio\VOICE.md
if not exist "D:\.000_AI\ComfyUI-Art-Dev\.venv\Scripts\python.exe" (
  echo Art Dev is not set up. Run:
  echo   powershell -ExecutionPolicy Bypass -File "D:\.000_AI\.00_Starter_BATs\Setup_ComfyUI_Art_Dev.ps1"
  pause
  exit /b 1
)
cd /d "D:\.000_AI\ComfyUI-Art-Dev"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
if not exist "D:\.000_AI_Studio_Lib\media\.02_Audio" mkdir "D:\.000_AI_Studio_Lib\media\.02_Audio"
".venv\Scripts\python.exe" main.py --listen 127.0.0.1 --port 8186 --auto-launch --enable-manager --use-ck-attention --output-directory "D:\.000_AI_Studio_Lib\media\.02_Audio" --disable-all-custom-nodes --whitelist-custom-nodes ComfyUI-Pixaroma ComfyUI-Qwen-TTS ComfyUI-PixaromaAudioShims ComfyUI-LatentSyncWrapper ComfyUI-DeepExtract
