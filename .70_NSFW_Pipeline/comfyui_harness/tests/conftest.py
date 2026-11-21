import sys
from pathlib import Path

# Add .70_NSFW_Pipeline so `comfyui_harness` resolves without install
_root = Path(__file__).resolve().parents[2]  # .70_NSFW_Pipeline
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
