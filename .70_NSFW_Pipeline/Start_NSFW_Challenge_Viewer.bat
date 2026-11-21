@echo off
title NSFW Challenge Scoreboard
cd /d "D:\.000_AI\.70_NSFW_Pipeline\scripts"
echo NSFW scoreboard -> http://127.0.0.1:8788/
echo Requires: queue_nsfw_challenges.py done, optional vlm_score_nsfw.py
python serve_nsfw_scoreboard.py --port 8788
pause
