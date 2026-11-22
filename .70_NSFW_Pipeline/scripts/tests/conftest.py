import sys
from pathlib import Path

# These tests import their sibling scripts as bare modules (`import profile_normalizer`,
# `from freeones_scraper import ...`), so .70_NSFW_Pipeline/scripts has to be importable before
# collection. `test_video_audio_pass.py` additionally crosses into voice-vault, whose package root
# is added for the same reason. Both are derived from this file's location, so pytest works from
# any working directory and in a clone.
_scripts = Path(__file__).resolve().parents[1]  # .70_NSFW_Pipeline/scripts
_voice_vault = Path(__file__).resolve().parents[3] / "voice-vault"  # voice_vault package root

for _path in (_scripts, _voice_vault):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))
