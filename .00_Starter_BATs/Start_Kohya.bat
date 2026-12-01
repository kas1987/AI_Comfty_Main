@echo off
title Kohya_ss Character LoRA
echo Starting Kohya_ss GUI on http://127.0.0.1:7860
echo Datasets: D:\.003_LoRA_Lab\data\training\
echo Outputs:  D:\.000_CUI\Models\loras\Pony\characters\
echo Docs:     D:\.003_LoRA_Lab\docs\training\README.md
cd /d "D:\.000_CUI\tools\kohya_ss"
where uv >nul 2>nul
if errorlevel 1 (
  echo uv not found. Install from https://astral.sh/uv then re-run.
  exit /b 1
)
git submodule update --init --recursive
uv run --link-mode=copy --index-strategy unsafe-best-match kohya_gui.py --noverify --listen 127.0.0.1 --server_port 7860 --inbrowser %*
