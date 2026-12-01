@echo off
title LM Studio lane caption
echo Loads the Atlas caption model for a later lane pass.
echo Stop ComfyUI-Art first. This 4070 runs one of them.
echo.
echo The model key the parsers call is qwen3-vl-8b-nsfw-caption-v4.5 on port 1234.
echo Chat preset: Atlas body lock, in %%USERPROFILE%%\.lmstudio\config-presets
echo.
echo When the model is loaded, one review tree is:
echo   cd /d D:\.102_Chromatic_Tele\.70_NSFW_Pipeline
echo   python -u scripts\profile_lane_parse.py --slug SLUG --tag-review --tag-dir PATH
echo Intake, before that, does not use LM Studio:
echo   python scripts\profile_image_intake.py --slug SLUG
echo.
set "LMS=%USERPROFILE%\.lmstudio\bin\lms.exe"
"%LMS%" server start
"%LMS%" load qwen3-vl-8b-nsfw-caption-v4.5 -y --gpu max -c 8192 --identifier qwen3-vl-8b-nsfw-caption-v4.5
"%LMS%" ps
