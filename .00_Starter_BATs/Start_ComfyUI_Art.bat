@echo off
title ComfyUI Art
echo Starting ComfyUI Art on http://127.0.0.1:8188
echo Stop the old ComfyUI first if it is already using port 8188.
cd /d "D:\.000_AI\ComfyUI-Art"
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
if not exist "D:\.000_AI_Studio_Lib\media\.01_StudioShoot" mkdir "D:\.000_AI_Studio_Lib\media\.01_StudioShoot"
".venv\Scripts\python.exe" main.py --listen 127.0.0.1 --port 8188 --auto-launch --enable-manager --output-directory "D:\.000_AI_Studio_Lib\media\.01_StudioShoot" --disable-all-custom-nodes --whitelist-custom-nodes websocket_image_save.py ComfyUI-GGUF ComfyUI-Pixaroma ComfyUI-KJNodes StudioShoot ComfyUI-Lora-Manager lora-manager-ui-dev ComfyUI-outputlists-combiner comfyui-image-browser rgthree-comfy cg-use-everywhere ComfyUI_essentials ComfyUI-Inspire-Pack ComfyUI-Impact-Pack ComfyUI-Impact-Subpack ComfyUI_UltimateSDUpscale comfyui-reactor-node ComfyUI-FaceLock ComfyUI-BustLock ComfyUI-CumPlate ComfyUI_Anthropometric_Metrics ComfyUI_Biometric_Auditor SesquiLSR
