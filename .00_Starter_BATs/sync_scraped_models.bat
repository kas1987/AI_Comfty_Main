@echo off
REM External scrape sync (G: Drive -> E:\scraped_models). Not the Art pipeline.
REM Active Art checkpoints live under D:\.000_CUI\Models\checkpoints\ — see PIPELINE_CHECKPOINTS.json
robocopy "G:\My Drive\scraped_models" "E:\scraped_models" /E /MT:16 /XX /XC /XN /XO /NP /LOG:"E:\scraped_models_sync.log"
echo Exit code: %ERRORLEVEL%
