@echo off
title ComfyUI Art Dev
echo Starting ComfyUI Art Dev on http://127.0.0.1:8189
echo This is the test worktree. Production Art on port 8188 is unchanged.
echo Stop Art or Audio first. This 4070 runs one ComfyUI session.
if not exist "D:\.000_AI\ComfyUI-Art-Dev\.venv\Scripts\python.exe" (
  echo Art Dev is not set up. Run:
  echo   powershell -ExecutionPolicy Bypass -File "D:\.000_AI\.00_Starter_BATs\Setup_ComfyUI_Art_Dev.ps1"
  pause
  exit /b 1
)
cd /d "D:\.000_AI\ComfyUI-Art-Dev"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
if not exist "D:\.000_AI_Studio_Lib\media\.01_StudioShoot\ArtDev" mkdir "D:\.000_AI_Studio_Lib\media\.01_StudioShoot\ArtDev"
".venv\Scripts\python.exe" main.py --listen 127.0.0.1 --port 8189 --auto-launch --enable-manager --use-ck-attention --output-directory "D:\.000_AI_Studio_Lib\media\.01_StudioShoot\ArtDev" --disable-all-custom-nodes --whitelist-custom-nodes websocket_image_save.py ComfyUI-GGUF ComfyUI-Pixaroma ComfyUI-KJNodes StudioShoot ComfyUI-Lora-Manager lora-manager-ui-dev ComfyUI-outputlists-combiner comfyui-image-browser rgthree-comfy cg-use-everywhere ComfyUI_essentials ComfyUI-Inspire-Pack ComfyUI-Impact-Pack ComfyUI-Impact-Subpack ComfyUI_UltimateSDUpscale comfyui-reactor-node ComfyUI-FaceLock ComfyUI-BustLock ComfyUI-CumPlate ComfyUI_Anthropometric_Metrics ComfyUI_Biometric_Auditor SesquiLSR
