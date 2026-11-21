"""Roots the ledger is allowed to read."""

from __future__ import annotations

import os
from pathlib import Path

# voice-vault/voice_vault/paths.py -> hub root is parents[2]
HUB = Path(__file__).resolve().parents[2]
PACKAGE_ROOT = Path(__file__).resolve().parents[1]

# Same studio media root as scripts/db_paths.py COMFY_AUDIO_OUT.
AUDIO_ROOT = Path(r"D:\.000_AI_Studio_Lib") / "media" / ".02_Audio"
VOICES_ROOT = HUB / "TTS" / "voices"


def db_file() -> Path:
    override = os.environ.get("VOICE_VAULT_DB")
    if override:
        return Path(override)
    return HUB / ".80_DBs" / "voice_vault.db"


def drop_root() -> Path:
    override = os.environ.get("VOICE_VAULT_DROP")
    if override:
        return Path(override)
    return PACKAGE_ROOT / "stages" / "audio_candidates"


def roots() -> dict[str, Path]:
    return {
        "drop": drop_root(),
        "audio": AUDIO_ROOT,
        "voices": VOICES_ROOT,
    }


def _is_inside(path: Path, root: Path) -> bool:
    if path == root:
        return True
    return root in path.parents


def classify(path: Path) -> tuple[str, str]:
    """Return (root_key, relative posix path) or raise if the file is outside the roots."""
    resolved = path.resolve()
    for key, root in roots().items():
        base = root.resolve()
        if _is_inside(resolved, base):
            relative = resolved.relative_to(base).as_posix()
            if not relative or relative == ".":
                raise ValueError("path must be a file under a voice root")
            return key, relative
    raise ValueError("path is outside the voice vault roots")


def resolve_stored(root_key: str, relative_path: str) -> Path:
    if root_key not in roots():
        raise ValueError(f"unknown audio root: {root_key}")
    if not relative_path or relative_path.startswith(("/", "\\")) or ".." in Path(relative_path).parts:
        raise ValueError("relative path escapes its root")
    root = roots()[root_key].resolve()
    candidate = (root / relative_path).resolve()
    if not _is_inside(candidate, root):
        raise ValueError("relative path escapes its root")
    return candidate
