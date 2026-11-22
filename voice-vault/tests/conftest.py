import sys
from pathlib import Path

# Make the `voice_vault` package importable without an editable install, so the suite runs the
# checked-out source rather than any copy that happens to exist in site-packages.
_root = Path(__file__).resolve().parents[1]  # voice-vault/
if str(_root) not in sys.path:
    sys.path.insert(0, str(_root))
