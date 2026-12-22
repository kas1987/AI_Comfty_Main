@echo off
title ComfyUI LoRA Manager (Standalone)
echo Starting ComfyUI-Lora-Manager standalone browser on http://127.0.0.1:8192
set PYTHONUTF8=1
set PYTHONIOENCODING=utf-8
cd /d "D:\.000_CUI\ComfyUI-Art\custom_nodes\ComfyUI-Lora-Manager"
"D:\.000_CUI\ComfyUI-Art\.venv\Scripts\python.exe" standalone.py --port 8192
